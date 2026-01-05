# 🎙️ Speech-to-Text Pipeline - Google Cloud

Sistema de transcrição automática de áudios usando Google Cloud Speech-to-Text.

## 📋 Funcionalidades

- ✅ Aceita qualquer formato de áudio (mp3, wav, ogg, m4a, etc)
- ✅ Conversão automática para WAV 16kHz mono
- ✅ Suporta áudios longos (até 480 minutos) via Long-Running Recognize
- ✅ Armazenamento de transcrições no BigQuery
- ✅ Métricas de latência (STT + processamento total)
- ✅ Trigger automático via Cloud Storage

## 🏗️ Arquitetura
```
Cloud Storage (Bucket)
       ↓ trigger
Cloud Function (Python 3.11)
       ↓
   1. Download áudio
   2. Conversão → WAV 16kHz
   3. Upload temporário (GCS)
   4. Speech-to-Text API
   5. Save → BigQuery
       ↓
BigQuery (stt_results.transcriptions)
```

## 📦 Stack

- **Runtime**: Python 3.11
- **Cloud Function**: 2ª geração
- **Storage**: Google Cloud Storage
- **STT**: Google Speech-to-Text API
- **Database**: BigQuery
- **Processing**: pydub

## 🚀 Deploy
```bash
gcloud functions deploy process_audio \
  --gen2 \
  --runtime python311 \
  --trigger-bucket=meu-bucket-stt \
  --entry-point=process_audio \
  --timeout=540s \
  --memory=2GB \
  --region=us-central1
```

## 📊 Schema BigQuery
```sql
CREATE TABLE `stt_results.transcriptions` (
  audio_id STRING,
  bucket STRING,
  transcription STRING,
  stt_latency_ms INT64,
  total_latency_ms INT64,
  duration_seconds FLOAT64,
  status STRING,
  timestamp TIMESTAMP
);
```

## 🧪 Teste
```bash
# Upload de teste
gsutil cp teste.mp3 gs://meu-bucket-stt/

# Ver logs
gcloud functions logs read process_audio --limit 50
```

## 📈 Custos Estimados

| Serviço | Preço | Uso Estimado |
|---------|-------|--------------|
| Cloud Function | $0.40/milhão invocações | Baixo |
| Cloud Storage | $0.020/GB/mês | Mínimo |
| Speech-to-Text | $0.024/min (batch) | Principal |
| BigQuery | $5/TB consultado | Mínimo |

**Exemplo**: 1000 áudios de 2min = ~$50/mês

## 👥 Autora

Quézia Demétrio - Digital Marketing & AI Automation Specialist

## 📄 Licença

MIT
