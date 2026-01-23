import json
import os
import boto3

# ====== CONFIG ======
SSM_ASSISTANT_ID_PATH = os.environ["SSM_VAPI_ASSISTANT_ID_PATH"]
SSM_API_KEY_PATH = os.environ["SSM_VAPI_API_KEY_PATH"]

ssm = boto3.client("ssm")


# ====== LAMBDA HANDLER ======
def lambda_handler(event, context):
    """
    Endpoint GET para obtener configuración de Vapi desde SSM
    """
    try:
        # Obtener credenciales desde SSM
        assistant_id = get_parameter_from_ssm(SSM_ASSISTANT_ID_PATH)
        api_key = get_parameter_from_ssm(SSM_API_KEY_PATH)
        
        # Responder con las credenciales
        response_data = {
            "assistant": assistant_id,
            "apiKey": api_key
        }
        
        print(f"✅ Configuración de Vapi enviada correctamente")
        return _response(200, response_data)
        
    except Exception as e:
        print(f"❌ ERROR obteniendo configuración: {str(e)}")
        return _response(500, {"error": "Error al obtener configuración de Vapi"})


# ====== SSM ======
def get_parameter_from_ssm(parameter_path):
    """Obtiene un parámetro desde SSM Parameter Store"""
    response = ssm.get_parameter(
        Name=parameter_path,
        WithDecryption=True
    )
    return response["Parameter"]["Value"]


# ====== RESPONSE ======
def _response(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "GET, OPTIONS"
        },
        "body": json.dumps(body, ensure_ascii=False)
    }