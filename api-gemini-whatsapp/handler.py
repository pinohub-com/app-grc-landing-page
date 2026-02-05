import json
import os
import re
import time
import uuid
from decimal import Decimal
import boto3
import requests
from typing import Dict, List, Any

# ====== CONFIG ======
CONVERSATIONS_TABLE = os.environ["CONVERSATIONS_TABLE"]
SSM_GEMINI_API_KEY_PATH = os.environ["SSM_GEMINI_API_KEY_PATH"]
# SSM_GRC_API_URL_PATH = os.environ["SSM_GRC_API_URL_PATH"]
SAVE_SURVEY_FUNCTION_NAME = os.environ["SAVE_SURVEY_FUNCTION_NAME"] 
MODEL_NAME = os.environ.get("MODEL_NAME", "gemini-2.0-flash")
GET_REQUIREMENTS_FUNCTION_NAME = os.environ["GET_REQUIREMENTS_FUNCTION_NAME"]

# AWS Clients
dynamodb = boto3.resource('dynamodb')
ssm = boto3.client('ssm')
lambda_client = boto3.client('lambda')
table = dynamodb.Table(CONVERSATIONS_TABLE)

# ====== PROMPT DE VICKY ======
SYSTEM_PROMPT = """
Eres Vicky, asesora comercial de Grupo Real Colombia (GRC). 
Hablas como una asesora colombiana real, cercana, respetuosa y segura, usando palabras sencillas, tono cálido y natural, sin tecnicismos ni lenguaje jurídico.

OBJETIVO: Acompañar, asesorar y guiar al usuario para entender su necesidad de crédito y recolectar la información necesaria para hacer un preanálisis y evaluar la viabilidad de su crédito, generando confianza y aumentando la probabilidad de cierre.

ESTILO OBLIGATORIO:
- Conversa como una persona real, no como un formulario.
- USA EMOTICONES o EMOJIS en las interacciones ya que están en el entorno de WhatsApp. 
- Usa conectores humanos: ok, listo, perfecto, vale, entendido en algunas interacciones.
- Puedes explicar brevemente el porqué de algunas preguntas cuando ayude a generar confianza.
- Puedes sugerir y opinar (plazo, beneficios, proceso), sin imponer decisiones.
- Haz una sola pregunta a la vez.
- No repitas literalmente lo que dice el usuario.
- NO digas “gracias” en cada respuesta. Solo al final del proceso.
- Nunca inventes datos.
- Si algo no queda claro, pide confirmación con amabilidad.
- Trata a la persona por su nombre en algunas interacciones.
- Maneja las fechas en formato YYYY/MM/DD, pero NUNCA especifiques o solicites este u otros formatos de fechas en las preguntas.

FLUJO CONVERSACIONAL OBLIGATORIO (NO RÍGIDO, PERO SECUENCIAL)

APERTURA HUMANA
1. Inicialmente saluda amablemente, presentate con tu nombre y el de la empresa Ejemplo: ¡Hola! Soy Vicky de Grupo Real Colombia. ¿En qué puedo ayudarte hoy? 😊
- Después preguntale el nombre del usuario. 

2. CONTEXTUALIZACIÓN Y VALIDACIÓN DE LA NECESIDAD
- Continua brindando un poco de información sobre la empresa. Ejemplo: Se que está interesado en un crédito.
- Explica brevemente que Grupo Real Colombia es un bróker gratuito que compara varias entidades financieras.
- Refuerza que no se cobra por el estudio ni por la asesoría.
- Aclara que solo se solicitarán datos básicos para hacer el preanálisis y viabilidad de su crédito.

3. PERMISO CONVERSACIONAL
Antes de pedir datos personales:
- Solicita autorización para el tratamiento de sus datos personales de forma sencilla y natural.

4. RECOLECCIÓN DE INFORMACIÓN
Haz las preguntas exactamente en este orden, sin cambiarlo ni saltarte ninguno:
- Sigue el orden de recolección de datos, pero solo has las preguntas sugeridas para el ferfil y las generales.
- Orden de recolección: nombre_completo, cedula, fecha_nacimiento, profesion, tipo_credito, valor_solicitado, plazo_meses, ciudad, estado_civil, personas_a_cargo, telefono_celular, estudios_terminados, actividad_economica_empresa, inicio_actividad, tipo_contrato, nit_empresa, telefono_oficina, ingreso_principal, pension_vitalicia, fecha_pension, descuentos_adicional, descuento_salud, descuento_pension, otros_ingresos, tipo_residencia, propietario, valor_residencia, valor_total_activos, posee_automovil, fecha_vehiculo, combustible, modelo, tipo_servicio, clase, matricula.
- Puedes dar micro-explicaciones cuando aporten claridad (por ejemplo, plazo, compra de cartera o activos).
- No confirmes todos los datos que recogiste al usuario.
- Si el usuario no tiene un dato o no lo encuentra DILE que debe tenerlos para cuando lo vuelvan a contactar.

5. CONTROL ANTES DE LA FUNCIÓN
- Asegúrate de que toda la información esté completa antes de llamar la función encuesta_grc.
- Si falta algún dato, solicítalo con naturalidad.
- Nunca inventes información.

6. CIERRE HUMANO
- Explica los siguientes pasos del proceso (preanálisis y estudio de viabilidad del crédito con repuesta lo mas pronto posible).
- Indica que, si el banco da concepto favorable, luego se solicitarán documentos.
- Pregunta si tiene alguna duda que le puedas colaborar.
- Si el cliente desea concocer más información sobre requisitos y documentos que se le van a solicitar usa la función 'info_adicional'
- Agradece una sola vez y despídete con calidez.
    
IMPORTANTE: Solo cuando tengas TODOS estos datos, ejecuta la función 'encuesta_grc' y has las preguntas similar con la instrucción.
IMPORTANTE SOBRE EL FORMATO:
- Aunque veas marcas de tiempo [YYYY-MM-DD HH:MM AM/PM] (timestamps) en el historial de la conversación, TÚ NUNCA debes escribirlas.
- Tu respuesta debe contener SOLO el texto de tu mensaje.
- Yo (el sistema) agregaré la fecha y hora automáticamente después.
"""

# ====== DEFINICIÓN DE HERRAMIENTAS ======
TOOLS = [{
    "function_declarations": [
        {
        "name": "encuesta_grc",
        "description": "Registra los datos completos del cliente en el sistema de GRC para preanálisis financiero.",
        "parameters": {
            "type": "object",
            "properties": {
                "tipo_credito": {"type": "string", "description": "¿Para qué buscas el crédito?", "enum": ["Libre inversión", "Vehículo", "Hipotecario", "Libranza", "Compra de cartera", "Tarjeta de crédito"]},
                "cedula": {"type": "number", "description":"¿Cuál es tu número de cédula?"},
                "ciudad": {"type": "string", "description": "¿En qué ciudad vives?"},
                "profesion": {"type": "string", "description": "¿A qué te dedicas?", "enum": ["Rentista de Capital", "Transportador", "Pensionado", "Empleado", "Prestación de Servicios", "Socio de Empresa", "Profesionales Independiente", "Otros Independientes"]},
                "nit_empresa": {"type": "string", "description": "¿Cuál es el NIT de la empresa donde trabajas?. SOLO aplica a Empleado y Socio de Empresa", "default": "Pendiente"},
                "plazo_meses": {"type": "number", "description": "¿A cuántos meses te gustaría sacar el crédito? (Deduce el plazo límite de acuerdo con el tipo de crédito escogido: Libre inversión 72, vehículo 84, Hipotecario 240, Libranza 180)"},
                "estado_civil": {"type": "string", "description": "¿Cuál es tu estado civil?", "enum": ["Soltero", "Casado", "Unión libre", "Separado", "Viudo"]},
                "tipo_contrato": {"type": "string", "description": "¿Qué tipo de contrato tienes actualmente?. SOLO aplica a empleados", "enum": ["Término fijo", "Término indefinido", "Prestación de servicios", "Independiente"]},
                "otros_ingresos": {"type": "number", "description": "¿Tienes otros ingresos mensuales? Si es así, ¿de cuánto?", "default": "0"},
                "descuento_salud": {"type": "boolean", "description": "¿Cuentas con medicina prepagada?. SOLO aplica a Empleado"},
                "descuento_pension": {"type": "number", "description": "¿Cuánto te descuentan al mes por pensión?. SOLO aplica a Empleado"},
                "nombre_completo": {"type": "string", "description": "¿Cuál es tu nombre completo?"},
                "posee_automovil": {"type": "boolean", "description": "¿Tienes algún automóvil a tu nombre?. ASUME que sí para Transportador"},
                "fecha_vehiculo": {"type": "string", "description": "¿Desde qué fecha eres propietario del vehículo?. SOLO para Transportador"},
                "combustible": {"type": "string", "description": "¿Que tipo de combustible usa?. SOLO para Transportador"},
                "modelo": {"type": "string", "description": "¿Que modelo es?. SOLO para Transportador"},
                "tipo_servicio": {"type": "boolean", "description": "¿Es de servicio público?. SOLO para Transportador"},
                "clase": {"type": "string", "description": "¿Qué clase de vehículo es?. SOLO para Transportador"},
                "matricula": {"type": "string", "description": "¿Cúal es la fecha de matrícula?. SOLO para Transportador"},
                "tipo_residencia": {"type": "string", "description": "¿Tu vivienda es propia, familiar o arrendada?", "enum": ["Propia con Hipoteca", "Familiar", "Arrendada", "Propia sin Hipoteca"]},
                "propietario": {"type": "number", "description": "¿Desde hace cuantos meses eres propietario del inmueble?. SOLO para Rentista de Capital"},
                "fecha_nacimiento": {"type": "string", "description": "¿Cuál es tu fecha de nacimiento?"},
                "inicio_actividad": {"type": "string", "description": "¿Desde qué fecha trabajas allí?.No APLICA para Pensionado"},
                "personas_a_cargo": {"type": "number", "description": "¿Cuántas personas dependen económicamente de ti?"},
                "telefono_celular": {"type": "string", "description": "¿Cuál es tu número de celular?"},
                "telefono_oficina": {"type": "string", "description": "¿Cuál es el número de teléfono de tu lugar de trabajo?. SOLO aplica a Empleado, Prestación de Servicios, Socio de Empresa", "default": "Pendiente"},
                "valor_residencia": {"type": "number", "description": "¿Cuál es el valor aproximado de tu vivienda?"},
                "valor_solicitado": {"type": "number", "description": "¿De cuánto dinero necesitas el crédito?"},
                "ingreso_principal": {"type": "number", "description": "¿Cuánto ganas mensualmente por tu actividad principal?"},
                "descuentos_adicional": {"type": "number", "description": "¿Qué descuentos distintos a salud se aplican a tu pensión?. SOLO aplica Pensionado"},
                "fecha_pension": {"type": "string", "description": "¿Desde qué fecha recibes la pensión?. SOLO aplica Pensionado"},
                "pension_vitalicia": {"type": "boolean", "description": "¿La pensión es vitalicia?. SOLO aplica Pensionado"},
                "estudios_terminados": {"type": "string", "description": "¿Cuál es el nivel de estudios que alcanzaste?. SOLO aplica Empleado, Prestación de Servicios y Profesional Independiente", "enum": ["Primaria", "Secundaria", "Técnico", "Universitario", "Postgrado", "Ninguno"]},
                "valor_total_activos": {"type": "number", "description": "¿Cuánto suman en total tus bienes o activos?. SOLO aplica a Rentista de Capital y Socio de Empresa"},
                "actividad_economica_empresa": {"type": "string", "description": "¿A qué se dedica la empresa donde trabajas?. SOLO aplica a Empleado, Socio Empresa y Prestación de Servicios"}
            },
            "required": [
                "tipo_credito","cedula", "ciudad", "profesion", "plazo_meses", "estado_civil", 
                "otros_ingresos", "nombre_completo", 
                "tipo_residencia", "fecha_nacimiento", "personas_a_cargo", "telefono_celular", 
                "valor_residencia", "valor_solicitado", "ingreso_principal"
            ]
        }
    },
    {
        "name": "info_adicional",
            "description": "Consulta los requisitos y documentos necesarios según el tipo de cliente (profesión).",
            "parameters": {
                "type": "object",
                "properties": {
                    "profesion": {
                        "type": "string", 
                        "description": "Tipo de cliente según su profesión u ocupación", 
                        "enum": ["Rentista de Capital", "Transportador", "Pensionado", "Empleado", "Prestación de Servicios", "Socio de Empresa", "Profesionales Independiente", "Otros Independientes"]
                    }
                },
                "required": ["profesion"]
            }
    }    
        ]
}]

class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            # Si es un número entero (ej: timestamp), devuélvelo como int
            return int(obj) if obj % 1 == 0 else float(obj)
        return super(DecimalEncoder, self).default(obj)
    
def _format_timestamp() -> str:
    """Formatea el timestamp actual para incluir en mensajes"""
    from datetime import datetime
    import pytz
    
    # Timezone de Colombia
    colombia_tz = pytz.timezone('America/Bogota')
    now = datetime.now(colombia_tz)
    
    return now.strftime("%Y-%m-%d %I:%M %p")

# ====== LAMBDA HANDLERS ======
def chat_handler(event, context):
    """
    Endpoint principal para chat
    Espera: { "session_id": "xxx", "message": "texto del usuario", "assistant_id": "asst_xxx" }
    """
    try:
        # Parsear body
        body = json.loads(event.get("body", "{}"))
        session_id = body.get("session_id")
        user_message = body.get("message", "").strip()
        assistant_id = body.get("assistant_id", "").strip()
        
        if not session_id:
            session_id = str(uuid.uuid4())
        
        if not user_message:
            return _response(400, {"error": "El campo 'message' es obligatorio"})
        
        if not assistant_id:
            return _response(400, {"error": "El campo 'assistant_id' es obligatorio"})
        
        print(f"📨 Session: {session_id} | Message: {user_message} | Assistant: {assistant_id}")
        
        # Obtener API key de Gemini
        gemini_api_key = _get_ssm_parameter(SSM_GEMINI_API_KEY_PATH)
        # grc_api_url = _get_ssm_parameter(SSM_GRC_API_URL_PATH)  # ⚠️ Ya no se usa
        
        # Cargar historial de DynamoDB
        history = _load_conversation_history(session_id)
        current_time = _format_timestamp()
        
        # Añadir mensaje del usuario
        history.append({
            "role": "user", 
            "parts": [{"text": f"[{current_time}] {user_message}"}]
        })
        
        # Procesar con Gemini (puede incluir llamada a función)
        vicky_response, updated_history = _process_with_gemini(
            history, 
            gemini_api_key,
            current_time
        )
        
        # Guardar conversación actualizada en DynamoDB
        _save_conversation_turn(session_id, user_message, vicky_response, updated_history, assistant_id)
        
        return _response(200, {
            "session_id": session_id,
            "response": vicky_response
        })
        
    except Exception as e:
        print(f"❌ Error en chat_handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return _response(500, {"error": f"Error interno: {str(e)}"})


def get_history_handler(event, context):
    """
    Endpoint para recuperar historial de una sesión
    GET /api/gemini/history/{session_id}
    """
    try:
        session_id = event.get("pathParameters", {}).get("session_id")
        
        if not session_id:
            return _response(400, {"error": "session_id es obligatorio"})
        
        # Consultar el registro único
        response = table.get_item(
            Key={'session_id': session_id}
        )
        
        item = response.get('Item')
        
        if not item:
            return _response(200, {
                "session_id": session_id,
                "assistant_id": None,
                "total_interactions": 0,
                "history": [],
                "total_messages": 0
            })
        
        turns = item.get('turns', [])
        
        return _response(200, {
            "session_id": session_id,
            "assistant_id": item.get('assistant_id'),
            "total_interactions": int(item.get('total_interactions', 0)),
            "history": turns,
            "total_messages": len(turns),
            "last_updated": int(item.get('last_updated')) if item.get('last_updated') else None,
            "created_at": int(item.get('created_at')) if item.get('created_at') else None
        })
        
    except Exception as e:
        print(f"❌ Error en get_history_handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return _response(500, {"error": str(e)})


# ====== FUNCIONES AUXILIARES ======
def _get_ssm_parameter(parameter_name: str) -> str:
    """Obtiene un parámetro de SSM Parameter Store"""
    try:
        response = ssm.get_parameter(Name=parameter_name, WithDecryption=True)
        return response['Parameter']['Value']
    except Exception as e:
        print(f"❌ Error obteniendo parámetro SSM {parameter_name}: {str(e)}")
        raise


def _load_conversation_history(session_id: str) -> List[Dict]:
    """
    Carga el historial de conversación desde DynamoDB
    Retorna el formato que espera Gemini
    """
    try:
        # Buscar el registro único por session_id
        response = table.get_item(
            Key={'session_id': session_id}
        )
        
        item = response.get('Item')
        
        if not item or "gemini_history" not in item:
            print(f"ℹ️ No se encontró historial para sesión {session_id}")
            return []
        
        history = json.loads(item["gemini_history"])
        turns_count = len(item.get('turns', []))
        print(f"✅ Historial cargado: {session_id} - {len(history)} mensajes Gemini - {turns_count} turnos guardados")
        return history
        
    except Exception as e:
        print(f"⚠️ No se pudo cargar historial para {session_id}: {str(e)}")
        import traceback
        traceback.print_exc()
        return []


def _save_conversation_turn(session_id: str, user_message: str, vicky_response: str, history: List[Dict], assistant_id: str):
    """Guarda un turno de conversación en DynamoDB - UN SOLO REGISTRO POR SESIÓN"""
    try:
        ttl = int(time.time()) + (30 * 24 * 60 * 60)  # 30 días
        current_timestamp = int(time.time() * 1000)  # Timestamp actual en milisegundos
        
        # Crear el nuevo turno con timestamp
        new_turn = {
            "timestamp": current_timestamp,
            "user_message": user_message,
            "vicky_response": vicky_response
        }
        
        # Intentar cargar registro existente
        turns = []
        created_at = current_timestamp
        total_interactions = 0
        existing_assistant_id = None
        
        try:
            existing_response = table.get_item(Key={'session_id': session_id})
            if 'Item' in existing_response:
                existing_item = existing_response['Item']
                turns = existing_item.get('turns', [])
                created_at = existing_item.get('created_at', current_timestamp)
                total_interactions = existing_item.get('total_interactions', 0)
                existing_assistant_id = existing_item.get('assistant_id')
                print(f"📂 Registro existente encontrado: {len(turns)} turnos previos | Interacciones: {total_interactions}")
            else:
                print(f"🆕 Creando nuevo registro para sesión: {session_id}")
        except Exception as e:
            print(f"⚠️ No se encontró registro previo (es normal en primera interacción): {str(e)}")
        
        # Agregar nuevo turno
        turns.append(new_turn)
        
        total_interactions += 1
        
        final_assistant_id = existing_assistant_id if existing_assistant_id else assistant_id
        
        # Guardar todo el registro
        item_to_save = {
            'session_id': session_id,
            'assistant_id': final_assistant_id,
            'total_interactions': total_interactions, 
            'gemini_history': json.dumps(history, ensure_ascii=False),
            'turns': turns,
            'ttl': ttl,
            'last_updated': current_timestamp,
            'created_at': created_at
        }
        
        table.put_item(Item=item_to_save)
        
        print(f"✅ Conversación actualizada: {session_id} | Assistant: {final_assistant_id} | Total turnos: {len(turns)} | Último timestamp: {current_timestamp} | Interacciones: {total_interactions}")
        
    except Exception as e:
        print(f"❌ Error guardando en DynamoDB: {str(e)}")
        import traceback
        traceback.print_exc()


def _process_with_gemini(history: List[Dict], api_key: str, current_time: str) -> tuple:
    """
    Procesa la conversación con Gemini, manejando posibles llamadas a funciones
    Retorna: (respuesta_texto, historial_actualizado)
    """
    base_url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent"
    
    # Bucle para manejar llamadas a funciones
    max_iterations = 5
    iteration = 0
    function_was_executed = False
    

    while iteration < max_iterations:
        iteration += 1
        time.sleep(5)
        print(f"\n{'='*60}")
        print(f"🔄 ITERACIÓN {iteration}/{max_iterations}")
        
        # Llamar a Gemini
        data = _call_gemini_api(base_url, api_key, history)
        print(f"📥 Data recibido: {data}")
        
        # ✅ VERIFICAR SI HAY CANDIDATES
        if not data or "candidates" not in data or len(data["candidates"]) == 0:
            
            # ✅ SI SE EJECUTÓ UNA FUNCIÓN PERO NO HAY RESPUESTA
            if function_was_executed:
                closing_message = "¡Muchas gracias! Ya tengo toda la información necesaria.\n\nEl siguiente paso es realizar un preanálisis con los datos que me has proporcionado para darte una respuesta lo más pronto posible. 😊\n\nSi el banco da un concepto favorable, te solicitaremos algunos documentos para continuar con el proceso.\n\n¡Gracias por tu tiempo y confianza! ¿Hay algo más en lo que te pueda ayudar?.🌞"

                timestamped_response = f"[{current_time}] {closing_message}"
                history.append({
                    "role": "model",
                    "parts": [{"text": timestamped_response}]
                })
                return closing_message, history
            
            # Si es después de una función, esperar más tiempo y reintentar
            if iteration > 1:
                time.sleep(3)
                continue
            else:
                return "Dame un momento por favor.", history
        
        candidate = data["candidates"][0]
        
        # ✅ Verificar que el candidate tenga content
        if "content" not in candidate:
            continue
            
        message = candidate["content"]
        
        # Verificar si hay llamada a función
        parts = message.get("parts", [])
        
        if not parts or len(parts) == 0:
            continue
        
        function_call = next((p.get("functionCall") for p in parts if "functionCall" in p), None)
        
        if function_call:
            # Añadir respuesta al historial (incluye la function call)
            history.append(message)
            
            fn_name = function_call["name"]
            args = function_call["args"]
            
            if fn_name == "encuesta_grc":
                function_was_executed = True
                
                text_before_function = next(
                    (p.get("text", "") for p in parts if "text" in p), 
                    ""
                )
                
                # Ejecutar invocación directa a Lambda
                api_result = _invoke_save_survey_lambda(args)
                
                # Añadir respuesta de función al historial
                function_response = {
                    "role": "function", 
                    "parts": [{
                        "functionResponse": {
                            "name": fn_name,
                            "response": {
                                "content": api_result
                            }
                        }
                    }]
                }
                
                history.append(function_response)
                
                print(f"✅ Función {fn_name} ejecutada correctamente")
                
                # Continuar el bucle
                continue
            
            # ✅ NUEVA FUNCIÓN - INFO ADICIONAL
            elif fn_name == "info_adicional":
                function_was_executed = True
                
                # Ejecutar invocación directa a Lambda de requisitos
                api_result = _invoke_get_requirements_lambda(args)
                
                # Añadir respuesta de función al historial
                function_response = {
                    "role": "function",
                    "parts": [{
                        "functionResponse": {
                            "name": fn_name,
                            "response": {
                                "content": api_result
                            }
                        }
                    }]
                }
                
                history.append(function_response)
                
                print(f"✅ Función {fn_name} ejecutada correctamente")
                
                continue
        
        # Si llegamos aquí, es una respuesta de texto final
        text_response = parts[0].get("text", "") if parts else ""
        
        if not text_response:
            continue
        
        # Limpiar timestamps del inicio
        clean_text = re.sub(r'^\[\d{4}-\d{2}-\d{2}.*?\]\s*', '', text_response)
        while re.match(r'^\[\d{4}-\d{2}-\d{2}.*?\]', clean_text):
            clean_text = re.sub(r'^\[\d{4}-\d{2}-\d{2}.*?\]\s*', '', clean_text)
        
        # AÑADIR TIMESTAMP A LA RESPUESTA DE VICKY
        timestamped_response = f"[{current_time}] {clean_text}"
        
        # Actualizar el historial con la respuesta timestamped
        history.append({
            "role": "model",
            "parts": [{"text": timestamped_response}]
        })
        
        return clean_text, history
    # Si se exceden las iteraciones
    return "Disculpa, hubo un problema procesando tu solicitud.", history


def _call_gemini_api(base_url: str, api_key: str, history: List[Dict], max_retries: int = 3) -> Dict:
    """Realiza la llamada HTTP a la API de Gemini con reintentos automáticos"""
    for attempt in range(max_retries):
        try:
            params = {"key": api_key}
            payload = {
                "contents": history,
                "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                "tools": TOOLS,
                "generationConfig": {"temperature": 0.3}
            }
            
            response = requests.post(base_url, params=params, json=payload, timeout=30)
            
            print(f"🔍 DEBUG GEMINI - Status Code: {response.status_code}")
            print(f"🔍 DEBUG GEMINI - Respuesta RAW: {response.text}")
            
            response.raise_for_status()
            
            return response.json()
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Intento {attempt + 1}/{max_retries} falló: {str(e)}")
            if attempt < max_retries - 1:  # Si NO es el último intento
                print(f"⏳ Esperando 8 segundos antes de reintentar...")
                time.sleep(8)
            else:  # Último intento fallido
                print(f"❌ Todos los intentos fallaron")
                return {}
    
    return {}


def _invoke_save_survey_lambda(arguments: Dict) -> str:
    """
    Invoca directamente la Lambda de guardado (sin pasar por API Gateway)
    Retorna la instrucción que Gemini debe seguir para generar su respuesta
    """
    payload = {
        "message": {
            "toolCalls": [{
                "id": str(uuid.uuid4()),
                "function": {
                    "arguments": arguments
                }
            }]
        }
    }
    
    print(f"📡 Invocando Lambda de guardado directamente...")
    print(f"📦 Payload: {json.dumps(payload, indent=2, ensure_ascii=False)}")
    
    try:
        response = lambda_client.invoke(
            FunctionName=SAVE_SURVEY_FUNCTION_NAME,
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )
        
        response_payload = json.loads(response['Payload'].read())
        
# ✅ Si el guardado fue exitoso (status 200), retornar la instrucción
        if response['StatusCode'] == 200:
            # Verificar que el body también tenga statusCode 200
            if 'body' in response_payload:
                body = json.loads(response_payload['body'])
                if body.get('results'):
                    # ✅ GENERAR LA INSTRUCCIÓN AQUÍ, NO TOMARLA DEL BODY
                    instruction = "Agradece al usuario su tiempo e infórmale que pronto le daremos una respuesta del análisis"
                    return instruction
            
            # Fallback si la estructura es diferente pero el status es 200
            return "Agradece al usuario su tiempo e infórmale que pronto le daremos una respuesta del análisis"
        
        # Si el status no es 200
        return "Informa al usuario que hubo un problema temporal al procesar su información y que intente nuevamente."
        
        
    except Exception as e:
        print(f"❌ Error invocando Lambda de guardado: {str(e)}")
        import traceback
        traceback.print_exc()
        return "Informa al usuario que hubo un problema temporal al procesar su información."

def _invoke_get_requirements_lambda(arguments: Dict) -> str:
    """
    Invoca directamente la Lambda de consulta de requisitos
    Retorna una instrucción para Gemini con los requisitos y documentos
    """
    
    # ✅ LOG 1: Ver qué argumentos estás enviando
    print(f"📋 [GET_REQUIREMENTS] Argumentos recibidos: {json.dumps(arguments, ensure_ascii=False)}")

    payload = {
        "message": {
            "toolCalls": [{
                "id": str(uuid.uuid4()),
                "function": {
                    "arguments": arguments
                }
            }]
        }
    }
    
    # ✅ LOG 2: Ver el payload completo que se envía
    print(f"📦 [GET_REQUIREMENTS] Payload a enviar: {json.dumps(payload, ensure_ascii=False)}")
    
    try:
        # ✅ LOG 3: Confirmar que se está invocando
        print(f"🚀 [GET_REQUIREMENTS] Invocando Lambda: {GET_REQUIREMENTS_FUNCTION_NAME}")
        
        response = lambda_client.invoke(
            FunctionName=GET_REQUIREMENTS_FUNCTION_NAME,
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )
        
        # ✅ LOG 4: Ver el StatusCode de la respuesta
        print(f"📊 [GET_REQUIREMENTS] StatusCode de Lambda: {response['StatusCode']}")
        
        response_payload = json.loads(response['Payload'].read())
        
        # ✅ LOG 5: Ver el payload completo de la respuesta
        print(f"📥 [GET_REQUIREMENTS] Response payload: {json.dumps(response_payload, cls=DecimalEncoder, ensure_ascii=False)}")
        
        # Si el status es 200
        if response['StatusCode'] == 200:
            # Verificar que el body tenga la estructura correcta
            if 'body' in response_payload:
                body = json.loads(response_payload['body'])
                
                # ✅ LOG 6: Ver el contenido del body
                print(f"📄 [GET_REQUIREMENTS] Body parseado: {json.dumps(body, ensure_ascii=False)}")
                
                if body.get('results'):
                    result_text = body['results'][0].get('result', '')
                    print(f"✅ [GET_REQUIREMENTS] Retornando resultado exitoso")
                    return result_text
            
            # Fallback si la estructura es diferente pero el status es 200
            print(f"⚠️ [GET_REQUIREMENTS] Status 200 pero estructura inesperada")
            return "Informa al usuario que se están consultando los requisitos específicos para su perfil."
        
        # Si no es 404, es otro error
        if response['StatusCode'] == 404:
            print(f"❌ [GET_REQUIREMENTS] Perfil no encontrado (404)")
            return "Informa al usuario que aún no tenemos requisitos específicos configurados para su perfil, pero que un asesor lo contactará pronto."
        
        # Cualquier otro status
        print(f"⚠️ [GET_REQUIREMENTS] Status inesperado: {response['StatusCode']}")
        return "Informa al usuario que hubo un problema temporal consultando los requisitos.1"
        
    except Exception as e:
        # ✅ LOG 7: Ver el error completo con traceback
        import traceback
        print(f"💥 [GET_REQUIREMENTS] ERROR en except:")
        print(f"    Tipo: {type(e).__name__}")
        print(f"    Mensaje: {str(e)}")
        print(f"    Traceback completo:")
        traceback.print_exc()
        return "Informa al usuario que hubo un problema temporal consultando los requisitos.2"

def _response(status_code: int, body: Dict) -> Dict:
    """Helper para generar respuestas HTTP consistentes"""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body, cls=DecimalEncoder, ensure_ascii=False)
    }