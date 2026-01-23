#!/bin/bash

# Script de despliegue para APP-GRC-UNIFIED (Stack Único)
# Uso: ./scripts/deploy.sh [stage]
# Ejemplos:
#   ./scripts/deploy.sh dev
#   ./scripts/deploy.sh prod

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
STAGE=${1:-dev}
REGION="us-east-1" # Región por defecto (ajustar si es necesario)

echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   APP-GRC-UNIFIED Deployment Script    ║${NC}"
echo -e "${BLUE}║          Stack Único Monolítico        ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"
echo ""

# Validate stage
if [[ ! "$STAGE" =~ ^(dev|test|staging|prod)$ ]]; then
    echo -e "${RED}❌ Error: Invalid stage '$STAGE'${NC}"
    echo -e "Valid stages: dev, test, staging, prod"
    exit 1
fi

# Confirm production deployment
if [ "$STAGE" == "prod" ]; then
    echo -e "${YELLOW}⚠️  WARNING: You are about to deploy to PRODUCTION!${NC}"
    read -p "Are you sure? (yes/no): " confirm
    if [ "$confirm" != "yes" ]; then
        echo -e "${RED}Deployment cancelled${NC}"
        exit 0
    fi
fi

echo -e "${GREEN}🚀 Deploying to stage: ${STAGE}${NC}"
echo ""

# Check prerequisites
echo -e "${BLUE}🔍 Checking prerequisites...${NC}"

# Check AWS CLI
if ! command -v aws &> /dev/null; then
    echo -e "${RED}❌ AWS CLI not found. Please install it first.${NC}"
    exit 1
fi

# Check AWS credentials
if ! aws sts get-caller-identity &> /dev/null; then
    echo -e "${RED}❌ AWS credentials not configured properly.${NC}"
    exit 1
fi

# Check Serverless Framework
if ! command -v serverless &> /dev/null; then
    echo -e "${RED}❌ Serverless Framework not found. Installing...${NC}"
    npm install -g serverless
fi

# Check that we're in the right directory
if [ ! -f "serverless.yml" ]; then
    echo -e "${RED}❌ serverless.yml not found. Are you in the project root?${NC}"
    exit 1
fi

# Check grc-main-infrastructure stack
echo -e "${BLUE}🔍 Verifying grc-main-infrastructure stack...${NC}"
if ! aws cloudformation describe-stacks --stack-name grc-main-infrastructure &> /dev/null; then
    echo -e "${RED}❌ Stack 'grc-main-infrastructure' not found.${NC}"
    echo -e "Please deploy grc-main-infrastructure first."
    exit 1
fi
echo -e "${GREEN}✓ grc-main-infrastructure found${NC}"

# Verify SSM parameters
echo -e "${BLUE}🔍 Verifying required SSM parameters...${NC}"
required_params=(
    "/grc/domain-name"
    "/grc/hosted-zone-id"
    "/grc/certificate-arn"
    "/grc/google/credentials"
    "/grc/gemini/api-key"
    "/grc/grc/api-url"
)

for param in "${required_params[@]}"; do
    if ! aws ssm get-parameter --name "$param" &> /dev/null; then
        echo -e "${YELLOW}⚠️  SSM parameter '$param' not found${NC}"
    else
        echo -e "${GREEN}✓ $param${NC}"
    fi
done

echo ""
echo -e "${GREEN}✓ All prerequisites met${NC}"
echo ""

# ======================================================
# PASO 1: Despliegue de Infraestructura y APIs (Serverless)
# ======================================================
echo -e "${BLUE}═══════════════════════════════════════${NC}"
echo -e "${BLUE} PASO 1: Deploying Stack Único (Serverless)${NC}"
echo -e "${BLUE}═══════════════════════════════════════${NC}"
echo ""

echo -e "${YELLOW}🚀 Deploying with Serverless Framework...${NC}"
serverless deploy --stage "$STAGE" --verbose

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Infraestructura lista. Iniciando carga de archivos...${NC}"
    
    # Entramos a la carpeta de la landing para que sus rutas relativas funcionen
    cd landing/deploy
    
    # 1. Primero compilamos (Genera build-artifacts/dev)
    bash ./build.sh "$STAGE" "$REGION"
    
    # 2. Luego subimos al S3 (Ahora que los nombres coinciden)
    bash ./deploy-after-build.sh "$STAGE" "$REGION"
    
    cd ../..
else
    exit 1
fi

# ======================================================
# PASO 2: Despliegue del Frontend (Landing Page)
# ======================================================
echo ""
echo -e "${BLUE}═══════════════════════════════════════${NC}"
echo -e "${BLUE} PASO 2: Deploying Landing Page Frontend${NC}"
echo -e "${BLUE}═══════════════════════════════════════${NC}"

PROJECT_ROOT=$(pwd)
LANDING_DEPLOY_SCRIPT="$PROJECT_ROOT/landing/deploy/deploy.sh"

if [ -f "$LANDING_DEPLOY_SCRIPT" ]; then
    echo -e "${YELLOW}🚀 Iniciando script de despliegue de Landing Page...${NC}"
    echo -e "Script: $LANDING_DEPLOY_SCRIPT"
    
    # Ejecutamos el script de landing pasando Stage y Región
    # Usamos 'bash' explícitamente para evitar problemas de permisos de ejecución
    bash "$LANDING_DEPLOY_SCRIPT" "$STAGE" "$REGION"
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Landing Page desplegada y sincronizada correctamente.${NC}"
    else
        echo -e "${RED}❌ Error: Falló el despliegue de la Landing Page.${NC}"
        # No hacemos exit aquí si queremos ver los outputs, o sí si es crítico. 
        # Normalmente queremos detener si falla.
        exit 1
    fi
else
    echo -e "${RED}❌ Error: No se encontró el script '$LANDING_DEPLOY_SCRIPT'${NC}"
    exit 1
fi

# ======================================================
# RESUMEN FINAL
# ======================================================
echo ""
echo -e "${BLUE}═══════════════════════════════════════${NC}"
echo -e "${GREEN}✅ FULL DEPLOYMENT COMPLETE!${NC}"
echo -e "${BLUE}═══════════════════════════════════════${NC}"
echo ""

# Get stack outputs
echo -e "${BLUE}📊 Stack Information:${NC}"
echo ""

get_stack_output() {
    local stack_name="app-grc-unified-$STAGE"
    local output_key=$1
    aws cloudformation describe-stacks \
        --stack-name "$stack_name" \
        --query "Stacks[0].Outputs[?OutputKey=='$output_key'].OutputValue" \
        --output text 2>/dev/null
}

echo -e "${YELLOW}Stack Name:${NC} app-grc-unified-${STAGE}"
echo ""

echo -e "${YELLOW}Landing Page:${NC}"
frontend_url=$(get_stack_output "GrcFrontendUrl")
cf_url=$(get_stack_output "CloudFrontDistributionUrl")
echo "  Frontend URL: $frontend_url"
echo "  CloudFront URL: $cf_url"
echo ""

echo -e "${YELLOW}APIs:${NC}"
api_url=$(get_stack_output "HttpApiUrl")
echo "  Base API URL: $api_url"
echo "  Survey Endpoint: ${api_url}/api/survey/save"
echo "  Gemini Chat: ${api_url}/api/gemini/chat"
echo "  Gemini History: ${api_url}/api/gemini/history/{session_id}"
echo ""

echo -e "${YELLOW}DynamoDB:${NC}"
table_name=$(get_stack_output "ConversationsTableName")
echo "  Conversations Table: $table_name"
echo ""

echo -e "${GREEN}🎉 Your unified stack is live!${NC}"
echo ""
echo -e "${BLUE}Useful commands:${NC}"
echo "  View logs (Survey):   serverless logs -f saveSurvey --stage $STAGE --tail"
echo "  View logs (Chat):     serverless logs -f chat --stage $STAGE --tail"
echo "  View logs (History): serverless logs -f getHistory --stage $STAGE --tail"
echo "  Stack info:           serverless info --stage $STAGE"
echo "  Remove stack:         serverless remove --stage $STAGE"
echo ""