import os
import time
from datetime import datetime
from google.cloud import storage, speech, bigquery
from pydub import AudioSegment

def process_audio(event, context):
    bucket_name = event['bucket']
    file_name = event['name']
    print(f"🎧 Novo áudio detectado: gs://{bucket_name}/{file_name}")
    
    start_total = time.time()
    
    storage_client = storage.Client()
    speech_client = speech.SpeechClient()
    bq_client = bigquery.Client()
    
    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(file_name)
    
    local_input = f"/tmp/{file_name}"
    local_wav = "/tmp/converted.wav"
    
    try:
        # Download
        blob.download_to_filename(local_input)
        print(f"📥 Áudio baixado: {local_input}")
        
        # Conversão
        audio = AudioSegment.from_file(local_input)
        duration_seconds = len(audio) / 1000.0
        print(f"⏱️ Duração: {duration_seconds:.2f}s ({duration_seconds/60:.1f} min)")
        
        # Converte e exporta
        audio = audio.set_frame_rate(16000).set_channels(1)
        audio.export(local_wav, format="wav")
        print(f"🔄 Convertido para WAV (16kHz mono)")
        
        # Upload do WAV convertido pro GCS (STT precisa ler de lá)
        converted_blob_name = f"temp-stt/{file_name}.wav"
        converted_blob = bucket.blob(converted_blob_name)
        converted_blob.upload_from_filename(local_wav)
        gcs_uri = f"gs://{bucket_name}/{converted_blob_name}"
        print(f"📤 WAV enviado: {gcs_uri}")
        
        # Configuração do STT
        audio_data = speech.RecognitionAudio(uri=gcs_uri)
        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=16000,
            language_code="pt-BR",
            enable_automatic_punctuation=True,
            model="latest_long",  # Modelo otimizado pra áudio longo
            use_enhanced=True,
            # Extras úteis:
            enable_word_time_offsets=False,  # Se quiser timestamps por palavra
            enable_speaker_diarization=False,  # Se quiser separar speakers
        )
        
        print("⏳ Iniciando transcrição assíncrona...")
        stt_start = time.time()
        
        # Long-Running Recognize (suporta até 480 minutos!)
        operation = speech_client.long_running_recognize(
            config=config, 
            audio=audio_data
        )
        
        print(f"🔄 Operação iniciada: {operation.operation.name}")
        
        # Aguarda conclusão (timeout 10min pra um áudio de 7min)
        response = operation.result(timeout=600)
        
        stt_latency_ms = int((time.time() - stt_start) * 1000)
        
        # Extrai transcrição
        transcription = " ".join(
            result.alternatives[0].transcript for result in response.results
        ).strip()
        
        total_latency_ms = int((time.time() - start_total) * 1000)
        
        # Salva no BigQuery
        dataset_ref = bq_client.dataset("stt_results")
        table_ref = dataset_ref.table("transcriptions")
        
        rows = [{
            "audio_id": file_name,
            "bucket": bucket_name,
            "transcription": transcription if transcription else None,
            "stt_latency_ms": stt_latency_ms,
            "total_latency_ms": total_latency_ms,
            "duration_seconds": duration_seconds,
            "status": "success" if transcription else "empty",
            "timestamp": datetime.utcnow().isoformat()
        }]
        
        bq_client.insert_rows_json(table_ref, rows)
        
        print(f"✅ Transcrição concluída!")
        print(f"   Duração áudio: {duration_seconds:.1f}s")
        print(f"   STT: {stt_latency_ms/1000:.1f}s | Total: {total_latency_ms/1000:.1f}s")
        
        if transcription:
            print("📝 Texto transcrito:")
            print("─" * 50)
            print(transcription[:500] + "..." if len(transcription) > 500 else transcription)
            print("─" * 50)
        else:
            print("⚠️ Nenhum texto detectado")
        
        # Limpa arquivo temporário do GCS
        converted_blob.delete()
        print("🗑️ Arquivo temporário removido do GCS")
            
    except Exception as e:
        total_latency_ms = int((time.time() - start_total) * 1000)
        print(f"❌ Erro: {e}")
        
        dataset_ref = bq_client.dataset("stt_results")
        table_ref = dataset_ref.table("transcriptions")
        
        rows = [{
            "audio_id": file_name,
            "bucket": bucket_name,
            "transcription": None,
            "stt_latency_ms": None,
            "total_latency_ms": total_latency_ms,
            "duration_seconds": None,
            "status": f"failed: {str(e)[:200]}",
            "timestamp": datetime.utcnow().isoformat()
        }]
        
        bq_client.insert_rows_json(table_ref, rows)
    
    finally:
        # Limpeza local
        for tmp_file in [local_input, local_wav]:
            if os.path.exists(tmp_file):
                os.remove(tmp_file)
                print(f"🗑️ Removido: {tmp_file}")
