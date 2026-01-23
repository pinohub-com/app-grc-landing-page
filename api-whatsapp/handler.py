import json
import time
import os
import boto3
import requests
import logging

# Configuración de logs
lambda_client = boto3.client('lambda')
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event, context):
    try:
        logger.info("LLAMA API WHATSAPP")
        logger.info(f"Event recibido: {json.dumps(event, indent=2, default=str)}")
        # --- 1. PARSEO DE ENTRADA (Igual que antes) ---
        if 'body' in event:
            body = json.loads(event['body']) if isinstance(event['body'], str) else event['body']
        else:
            body = event

        data = body.get('data', {})
        key = data.get('key', {})
        message_info = data.get('message', {})
        remote_jid = key.get('remoteJid')
        from_me = key.get('fromMe')
        
        user_message = message_info.get('conversation') or message_info.get('extendedTextMessage', {}).get('text')

        # --- 2. VALIDACIÓN ---
        if from_me is True or not user_message:
            return {'statusCode': 200, 'body': json.dumps('Ignored')}

        # --- 3. ESPERA (5 segundos) ---
        # time.sleep(5)

        # --- 4. INVOCACIÓN DIRECTA AL AGENTE GEMINI (Cambio Principal) ---
        # Usamos el nombre de la función que definimos en serverless.yml
        gemini_function_name = os.environ.get('GEMINI_FUNCTION_NAME')
        
        payload = {
            "body": json.dumps({ # El agente espera el body como string por su estructura actual
                "session_id": f"session_{remote_jid}",
                "message": user_message,
                "assistant_id": "assistant-grc-15012026"
            })
        }

        logger.info(f"Invocando Lambda Gemini: {gemini_function_name}")
        
        response_gemini = lambda_client.invoke(
            FunctionName=gemini_function_name,
            InvocationType='RequestResponse', # Espera la respuesta
            Payload=json.dumps(payload)
        )
        
        # Leer el stream de respuesta de la Lambda
        response_payload = json.loads(response_gemini['Payload'].read())
        
        # La Lambda Gemini devuelve un status 200 y un 'body' con la respuesta
        if response_payload.get('statusCode') == 200:
            ai_data = json.loads(response_payload['body'])
            ai_response_text = ai_data.get('response')
        else:
            raise Exception(f"Error en Gemini Lambda: {response_payload}")

        # --- 5. RESPUESTA A EVOLUTION API (Igual que antes) ---
        evo_ip = os.environ.get('EVO_IP')
        evo_port = os.environ.get('EVO_PORT')
        evo_api_key = os.environ.get('EVO_API_KEY')
        
        evo_api_url = f"http://{evo_ip}:{evo_port}/message/sendText/grc-whatsapp-agent"
        
        logger.info(f"URL Final construida: {evo_api_url}")
        
        evo_payload = {
            "number": remote_jid,
            "text": ai_response_text
        }
        
        evo_headers = {
            "apikey": evo_api_key,
            "Content-Type": "application/json"
        }

        #time.sleep(20)
        requests.post(evo_api_url, json=evo_payload, headers=evo_headers)

        return {'statusCode': 200, 'body': json.dumps('OK')}

    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return {'statusCode': 500, 'body': json.dumps(str(e))}