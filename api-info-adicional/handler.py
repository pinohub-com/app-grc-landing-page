import json
import os
import boto3

# ====== CONFIG ======
CLIENT_REQUIREMENTS_TABLE = os.environ["CLIENT_REQUIREMENTS_TABLE"]

# AWS Clients
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(CLIENT_REQUIREMENTS_TABLE)


# ====== LAMBDA HANDLER ======
def lambda_handler(event, context):
    """
    Consulta requisitos y documentos según tipo de cliente (profesión)
    
    Entrada esperada (estructura VAPI):
    {
        "message": {
            "toolCalls": [{
                "id": "call_xxx",
                "function": {
                    "arguments": {
                        "profesion": "Empleado"
                    }
                }
            }]
        }
    }
    
    Salida (estructura VAPI):
    {
        "results": [{
            "toolCallId": "call_xxx",
            "result": "Informa al usuario que los requisitos son: ... y la documentación que deberá presentar es: ..."
        }]
    }
    """
    
    # 1. Parsear entrada (mismo formato que survey)
    body = json.loads(event.get("body", "{}")) if isinstance(event.get("body"), str) else event
    
    try:
        tool_call = body["message"]["toolCalls"][0]
        tool_call_id = tool_call["id"]
        arguments = tool_call["function"]["arguments"]
    except (KeyError, IndexError, TypeError) as e:
        print(f"❌ Error parseando body: {str(e)}")
        return _response(400, {"error": "Estructura de entrada inválida"})
    
    # 2. Extraer profesión
    profesion = arguments.get("profesion", "").strip()
    
    if not profesion:
        return _response(400, {"error": "El campo 'profesion' es obligatorio"})
    
    print(f"🔍 Consultando requisitos para profesión: {profesion}")
    
    # 3. Consultar DynamoDB
    try:
        response = table.get_item(
            Key={'tipo_cliente': profesion}
        )
        
        item = response.get('Item')
        
        if not item:
            print(f"⚠️ No se encontraron datos para: {profesion}")
            return _response(404, {
                "error": f"No se encontraron requisitos para la profesión: {profesion}"
            })
        
        requisitos = item.get('requisitos', 'No especificados')
        documentos = item.get('documentos', 'No especificados')
        
        print(f"✅ Datos encontrados - Requisitos: {requisitos[:50]}... | Documentos: {documentos[:50]}...")
        
    except Exception as e:
        print(f"❌ Error consultando DynamoDB: {str(e)}")
        import traceback
        traceback.print_exc()
        return _response(500, {"error": f"Error consultando base de datos: {str(e)}"})
    
    # 4. Construir instrucción para el agente
    instruction = (
        f"Informa al usuario que los requisitos son: {requisitos}. "
        f"Y la documentación que deberá presentar es: {documentos}"
    )
    
    # 5. Responder con estructura VAPI
    response_data = {
        "results": [
            {
                "toolCallId": tool_call_id,
                "result": instruction
            }
        ]
    }
    
    print(f"📤 RESPUESTA: {json.dumps(response_data, ensure_ascii=False)}")
    return _response(200, response_data)


# ====== RESPONSE HELPER ======
def _response(status, body):
    """Helper para generar respuestas HTTP consistentes"""
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body, ensure_ascii=False)
    }