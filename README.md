# APP-GRC-UNIFIED

Stack unificado que consolida todos los servicios GRC en **un solo stack de CloudFormation**:
- **Landing Page** (S3 + CloudFront)
- **API Survey** (Lambda + API Gateway)
- **API Gemini Agent** (Lambda + API Gateway + DynamoDB)

## 📋 Requisitos Previos

1. **Node.js** >= 18.0.0
2. **Python** >= 3.11
3. **AWS CLI** configurado con credenciales válidas
4. **Serverless Framework** v4
5. **Stack grc-main-infrastructure** desplegado (provee SSM parameters)

## 🏗️ Estructura del Proyecto

```
APP-GRC-UNIFIED/
├── serverless.yml                   # ⭐ Configuración única del stack
├── package.json                     # Dependencias Node.js
├── requirements.txt                 # Dependencias Python
├── .gitignore
├── README.md
│
├── api-survey/                      # 🔌 API para guardar encuestas
│   ├── handler.py                   # Lambda handler
│   └── requirements.txt
│
├── api-gemini/                      # 🤖 API Gemini chat agent
│   ├── handler.py                   # Lambda handlers
│   ├── requirements.txt
│   └── api-docs.md
│
├── landing/                         # 🌐 Static website
│   ├── src/                         # Código fuente del frontend
│   └── deploy/                      # Scripts de build y deploy
│
├── scripts/                         # 🛠️ Scripts de utilidad
│   └── deploy.sh
│
└── docs/                            # 📚 Documentación adicional
```

## 🚀 Instalación

### 1. Clonar el proyecto

```bash
cd M:\Pinohub\app-grc-unified
```

### 2. Instalar dependencias

```bash
# Instalar dependencias Node.js
npm install
```

## 🔧 Configuración

### Verificar SSM Parameters

Asegúrate de que `grc-main-infrastructure` esté desplegado:

```bash
aws cloudformation describe-stacks --stack-name grc-main-infrastructure
```

Verifica los SSM parameters requeridos:

```bash
# Parameters requeridos por todos los servicios
aws ssm get-parameter --name /grc/domain-name
aws ssm get-parameter --name /grc/hosted-zone-id
aws ssm get-parameter --name /grc/certificate-arn

# Parameters requeridos por api-survey
aws ssm get-parameter --name /grc/google/credentials --with-decryption

# Parameters requeridos por api-gemini
aws ssm get-parameter --name /grc/gemini/api-key --with-decryption
aws ssm get-parameter --name /grc/grc/api-url
```

## 🚀 Despliegue

### Desplegar el Stack Único

```bash
# Método 1: Comando directo (Recomendado)
serverless deploy --stage dev --verbose

# Método 2: Con npm script
npm run deploy:dev

# Método 3: Con script bash (Git Bash/WSL)
./scripts/deploy.sh dev
```

### Desplegar a Producción

```bash
serverless deploy --stage prod --verbose
```

## 🔍 Verificación Post-Despliegue

### 1. Ver información del stack

```bash
serverless info --stage dev
```

### 2. Verificar stack en CloudFormation

```bash
# Ver stack único
aws cloudformation describe-stacks --stack-name app-grc-unified-dev

# Listar todos los outputs
aws cloudformation describe-stacks --stack-name app-grc-unified-dev --query "Stacks[0].Outputs" --output table
```

### 3. Obtener URLs de los servicios

```bash
# Obtener URL base del API
aws cloudformation describe-stacks --stack-name app-grc-unified-dev --query "Stacks[0].Outputs[?OutputKey=='HttpApiUrl'].OutputValue" --output text

# Landing Page URL
aws cloudformation describe-stacks --stack-name app-grc-unified-dev --query "Stacks[0].Outputs[?OutputKey=='GrcFrontendUrl'].OutputValue" --output text
```

## 🔗 Endpoints del API

Todos los endpoints están bajo el mismo API Gateway HTTP:

### API Survey
- **POST** `/api/survey/save` - Guardar encuesta

### API Gemini
- **POST** `/api/gemini/chat` - Enviar mensaje al chat
- **GET** `/api/gemini/history/{session_id}` - Obtener historial de conversación

### Ejemplo de uso:

```bash
# Obtener URL base
API_URL=$(aws cloudformation describe-stacks --stack-name app-grc-unified-dev --query "Stacks[0].Outputs[?OutputKey=='HttpApiUrl'].OutputValue" --output text)

# Testear Survey API
curl -X POST "${API_URL}/api/survey/save" \
  -H "Content-Type: application/json" \
  -d '{"test": "data"}'

# Testear Gemini Chat
curl -X POST "${API_URL}/api/gemini/chat" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "test-123", "message": "Hola"}'

# Obtener historial
curl -X GET "${API_URL}/api/gemini/history/test-123"
```

## 📊 Monitoreo

### Ver logs en tiempo real

```bash
# Logs de API Survey
serverless logs -f saveSurvey --stage dev --tail

# Logs de API Gemini Chat
serverless logs -f chat --stage dev --tail

# Logs de API Gemini History
serverless logs -f getHistory --stage dev --tail
```

### CloudWatch Logs

```bash
# Listar log groups
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/app-grc-unified
```

## 🔄 Actualización del Stack

Para actualizar el stack después de hacer cambios:

```bash
# Desplegar cambios
serverless deploy --stage dev --verbose

# Desplegar solo una función específica (más rápido)
serverless deploy function -f saveSurvey --stage dev
serverless deploy function -f chat --stage dev
serverless deploy function -f getHistory --stage dev
```

## 🗑️ Eliminación de Recursos

### Eliminar el stack completo

```bash
# DEV
serverless remove --stage dev --verbose

# PROD (¡CUIDADO!)
serverless remove --stage prod --verbose
```

Esto eliminará:
- ✅ S3 Bucket (landing)
- ✅ CloudFront Distribution
- ✅ 3 Funciones Lambda
- ✅ API Gateway HTTP API
- ✅ Tabla DynamoDB
- ✅ Roles IAM

## 📦 Recursos AWS Creados

El stack `app-grc-unified-{stage}` contiene:

| Recurso | Nombre | Descripción |
|---------|--------|-------------|
| **CloudFormation Stack** | `app-grc-unified-dev` | Stack único con todos los recursos |
| **S3 Bucket** | `app-grc-unified-landing-dev-{account}` | Hosting del landing page |
| **CloudFront Distribution** | (auto-generado) | CDN para el landing |
| **Lambda Function** | `app-grc-unified-save-survey-dev` | API Survey |
| **Lambda Function** | `app-grc-unified-chat-dev` | API Gemini Chat |
| **Lambda Function** | `app-grc-unified-get-history-dev` | API Gemini History |
| **API Gateway (HTTP)** | (auto-generado) | Endpoints compartidos |
| **DynamoDB Table** | `app-grc-unified-conversations-dev` | Historial de conversaciones |
| **IAM Role** | (auto-generado) | Permisos para Lambdas |

## 💰 Estimación de Costos (Aproximada)

Por stage con uso moderado:

| Servicio | Costo Mensual Estimado |
|----------|------------------------|
| **S3** | $1 - $5 |
| **CloudFront** | $5 - $20 |
| **Lambda** | $0 - $5 (dentro de free tier) |
| **API Gateway HTTP** | $1 - $5 |
| **DynamoDB** | $1 - $10 (on-demand) |
| **CloudWatch Logs** | $1 - $3 |
| **Total por stage** | **$10 - $50/mes** |

## 🔒 Seguridad

- ✅ S3 buckets con acceso bloqueado públicamente
- ✅ CloudFront OAC para acceso seguro a S3
- ✅ IAM roles con permisos mínimos necesarios
- ✅ HTTPS obligatorio en CloudFront
- ✅ Secrets almacenados en SSM Parameter Store
- ✅ DynamoDB con Point-in-Time Recovery habilitado
- ✅ CORS configurado correctamente

## 📈 Ventajas del Stack Único

### ✅ Gestión Simplificada
- Un solo stack en CloudFormation
- Un solo comando para desplegar todo
- Configuración centralizada en un archivo

### ✅ Costos Optimizados
- API Gateway HTTP (más económico que REST)
- Roles IAM compartidos
- DynamoDB on-demand (paga por uso)

### ✅ Mejor Organización
- Todos los recursos relacionados juntos
- Fácil de encontrar en AWS Console
- Naming convention consistente

### ✅ Despliegue Más Rápido
- Deploy de todo en ~3-5 minutos
- CloudFormation maneja dependencias
- Rollback automático en caso de error

## 🛠️ Comandos Útiles

### Información del Stack

```bash
# Ver información completa
serverless info --stage dev

# Ver solo outputs
aws cloudformation describe-stacks --stack-name app-grc-unified-dev --query "Stacks[0].Outputs" --output table

# Ver estado del stack
aws cloudformation describe-stacks --stack-name app-grc-unified-dev --query "Stacks[0].StackStatus" --output text
```

### Recursos AWS

```bash
# Listar funciones Lambda
aws lambda list-functions --query "Functions[?contains(FunctionName, 'app-grc-unified')].FunctionName" --output table

# Ver tabla DynamoDB
aws dynamodb describe-table --table-name app-grc-unified-conversations-dev

# Ver distribución de CloudFront
aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='CloudFront distribution for app-grc-unified-dev'].{Id:Id,DomainName:DomainName}" --output table
```

### Invalidar Cache de CloudFront

```bash
# Obtener Distribution ID
DIST_ID=$(aws cloudformation describe-stacks --stack-name app-grc-unified-dev --query "Stacks[0].Outputs[?OutputKey=='CloudFrontDistributionId'].OutputValue" --output text)

# Invalidar cache
aws cloudfront create-invalidation --distribution-id $DIST_ID --paths "/*"
```

## 🐛 Troubleshooting

### Error: Stack already exists

Si ya existe un stack con ese nombre, elimínalo primero:

```bash
serverless remove --stage dev
```

### Error: Parameter not found

Verifica que `grc-main-infrastructure` esté desplegado:

```bash
aws cloudformation describe-stacks --stack-name grc-main-infrastructure
```

### Error: No module named 'xxx'

Verifica que `requirements.txt` tenga todas las dependencias y que el plugin `serverless-python-requirements` esté instalado:

```bash
npm install
```

### Logs de errores en CloudFormation

```bash
# Ver eventos del stack
aws cloudformation describe-stack-events --stack-name app-grc-unified-dev --query "StackEvents[?ResourceStatus=='CREATE_FAILED']" --output table
```

## 📚 Documentación Adicional

### Serverless Framework
- [Documentación oficial](https://www.serverless.com/framework/docs)
- [AWS Lambda](https://docs.aws.amazon.com/lambda/)
- [API Gateway HTTP API](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api.html)

### AWS Services
- [CloudFormation](https://docs.aws.amazon.com/cloudformation/)
- [CloudFront](https://docs.aws.amazon.com/cloudfront/)
- [DynamoDB](https://docs.aws.amazon.com/dynamodb/)
- [S3](https://docs.aws.amazon.com/s3/)

## 🤝 Contribución

Para contribuir al proyecto:

1. Crear una rama feature
2. Desarrollar y testear localmente
3. Desplegar en stage 'dev' o 'test'
4. Crear Pull Request
5. Una vez aprobado, desplegar a 'prod'

## 📞 Soporte

Para reportar issues o solicitar features, contactar al equipo de desarrollo GRC.

## 📄 Licencia

ISC

---

**Stack Name:** `app-grc-unified-{stage}`  
**Regions:** us-east-1  
**Framework:** Serverless Framework v4  
**Last Updated:** Enero 2025