import json
import os
import boto3
import requests

# ====== CONFIG ======
SSM_CREDENTIALS_PATH = os.environ["SSM_CREDENTIALS_PATH"]

ssm = boto3.client("ssm")


# ====== LAMBDA HANDLER ======
def lambda_handler(event, context):
    # 1. Leer entrada de VAPI
    body = json.loads(event.get("body", "{}")) if isinstance(event.get("body"), str) else event
    
    try:
        tool_call = body["message"]["toolCalls"][0]
        tool_call_id = tool_call["id"]
        arguments = body["message"]["toolCalls"][0]["function"]["arguments"]
    except (KeyError, IndexError, TypeError):
        return _response(400, {"error": "No se pudo extraer datos del body de VAPI"})
    
    print(f"DATOS RECIBIDOS: {json.dumps(arguments, ensure_ascii=False)}")

    # 2. Obtener credenciales desde SSM
    try:
        credentials = get_credentials_from_ssm()
    except Exception as e:
        print(f"ERROR obteniendo credenciales SSM: {str(e)}")
        return _response(500, {"error": "Error al obtener credenciales"})

    # 3. Obtener Access Token de Google
    try:
        access_token = get_google_access_token(credentials)
    except Exception as e:
        print(f"ERROR obteniendo access token: {str(e)}")
        return _response(500, {"error": "Error de autenticación con Google"})

    # 4. Preparar datos para inserción (orden específico)
    datos_fila = [
        str(arguments.get("cedula", "")),
        arguments.get("nombre_completo", ""),
        arguments.get("fecha_nacimiento", ""),
        arguments.get("profesion", ""),
        arguments.get("tipo_credito", ""),
        str(arguments.get("valor_solicitado", "")),
        str(arguments.get("plazo_meses", "")),
        arguments.get("ciudad", ""),
        arguments.get("estado_civil", ""),
        str(arguments.get("personas_a_cargo", "")),
        arguments.get("telefono_celular", ""),
        arguments.get("estudios_terminados", ""),
        arguments.get("actividad_economica_empresa", ""),
        arguments.get("inicio_actividad", ""),
        arguments.get("tipo_contrato", ""),
        arguments.get("nit_empresa", ""),
        arguments.get("telefono_oficina", ""),
        str(arguments.get("ingreso_principal", "")),
        "Sí" if arguments.get("pension_vitalicia", False) else "No",
        arguments.get("fecha_pension", ""),
        str(arguments.get("descuentos_adicional", "")),
        "Sí" if arguments.get("descuento_salud", False) else "No",
        str(arguments.get("descuento_pension", "")),
        str(arguments.get("otros_ingresos", "")),
        arguments.get("tipo_residencia", ""),
        str(arguments.get("propietario", "")),
        str(arguments.get("valor_residencia", "")),
        str(arguments.get("valor_total_activos", "")),
        "Sí" if arguments.get("posee_automovil", False) else "No",
        arguments.get("fecha_vehiculo", ""),
        arguments.get("combustible", ""),
        arguments.get("modelo", ""),
        "Sí" if arguments.get("tipo_servicio", False) else "No",
        arguments.get("clase", ""),
        arguments.get("matricula", "")
    ]

    # 5. Insertar en Google Sheets
    try:
        insert_to_sheets(access_token, credentials["spreadsheet_id"], datos_fila)
        print("✅ Datos insertados exitosamente en Google Sheets")
    except Exception as e:
        print(f"ERROR insertando en Sheets: {str(e)}")
        return _response(500, {"error": f"Error al guardar datos: {str(e)}"})

    # 6. Responder a VAPI
    response_data = {
        "results": [
            {
                "toolCallId": tool_call_id,
                "result": "Agradece al usuario su tiempo e infórmale que pronto le daremos una respuesta del análisis y preguntale si tiene más dudas que le puedas colaborar"
            }
        ]
    }

    print(f"RESPUESTA A VAPI: {json.dumps(response_data, ensure_ascii=False)}")
    return _response(200, response_data)


# ====== SSM ======
def get_credentials_from_ssm():
    """Obtiene credenciales de Google desde SSM Parameter Store"""
    response = ssm.get_parameter(
        Name=SSM_CREDENTIALS_PATH,
        WithDecryption=True
    )
    return json.loads(response["Parameter"]["Value"])


# ====== GOOGLE OAUTH ======
def get_google_access_token(credentials):
    """Intercambia refresh token por access token"""
    url_token = "https://oauth2.googleapis.com/token"
    
    payload = {
        'client_id': credentials["client_id"],
        'client_secret': credentials["client_secret"],
        'refresh_token': credentials["refresh_token"],
        'grant_type': 'refresh_token'
    }
    
    response = requests.post(url_token, data=payload, timeout=10)
    
    if response.status_code != 200:
        raise Exception(f"Error obteniendo access token: {response.text}")
    
    token_data = response.json()
    access_token = token_data.get('access_token')
    
    if not access_token:
        raise Exception("No se recibió access_token en la respuesta")
    
    return access_token


# ====== GOOGLE SHEETS ======
def insert_to_sheets(access_token, spreadsheet_id, datos_fila):
    """Inserta una fila en Google Sheets"""
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/A1:append?valueInputOption=USER_ENTERED"
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    body = {
        "values": [datos_fila]
    }
    
    response = requests.post(url, headers=headers, json=body, timeout=15)
    
    if response.status_code != 200:
        raise Exception(f"Error en Google Sheets API: {response.text}")
    
    return response.json()


# ====== RESPONSE ======
def _response(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body, ensure_ascii=False)
    }