/**
 * Vapi AI Assistant Integration - Vicky
 * Script para integrar el asistente de llamadas IA
 */

var vapiInstance = null;

// Configuración de Vapi
const vapiConfig = {
  assistant: null, // Se cargará desde la API
  apiKey: null,    // Se cargará desde la API
  buttonConfig: {
    position: "bottom-right",
    offset: "40px",
    width: "50px",
    height: "50px",
    idle: {
      color: `rgb(93, 254, 202)`,
      type: "pill",
      title: "¿Tienes preguntas?",
      subtitle: "Habla con Vicky",
      icon: `https://unpkg.com/lucide-static@0.321.0/icons/phone.svg`,
    },
    loading: {
      color: `rgb(93, 124, 202)`,
      title: "Conectando...",
      subtitle: "Por favor espera",
      icon: `https://unpkg.com/lucide-static@0.321.0/icons/loader-2.svg`,
    },
    active: {
      color: `rgb(255, 0, 0)`,
      title: "Llamada activa",
      subtitle: "Vicky está escuchando",
      icon: `https://unpkg.com/lucide-static@0.321.0/icons/phone-call.svg`,
    },
  }
};

// Configuración del Chat API
const chatConfig = {
  endpoint: 'https://w028ziyow5.execute-api.us-east-1.amazonaws.com/api/gemini/chat', 
  assistantId: 'assistant-grc-15012026', 
  sessionId: null, 
};

// Estado del chat
const chatState = {
  messages: [],
  isOpen: false,
  isLoading: false,
};

/**
 * Obtiene la configuración de Vapi desde la API
 */
async function fetchVapiConfig() {
  try {

    const API_ENDPOINT = 'https://w028ziyow5.execute-api.us-east-1.amazonaws.com/api/vapi/config';
    
    const response = await fetch(API_ENDPOINT);
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const config = await response.json();
    
    // Actualizar configuración global
    vapiConfig.assistant = config.assistant;
    vapiConfig.apiKey = config.apiKey;
    
    return true;
    
  } catch (error) {
    console.error('❌ Error al obtener configuración de Vapi:', error);
    return false;
  }
}

/**
 * Inicializa el SDK de Vapi
 */
async function initVapi() {
  // Primero obtener la configuración desde la API
  const configLoaded = await fetchVapiConfig();
  
  if (!configLoaded) {
    console.error('❌ No se pudo cargar la configuración de Vapi');
    return;
  }
  
  (function (d, t) {
    var g = document.createElement(t),
      s = d.getElementsByTagName(t)[0];
    g.src = "https://cdn.jsdelivr.net/gh/VapiAI/html-script-tag@latest/dist/assets/index.js";
    g.defer = true;
    g.async = true;
    s.parentNode.insertBefore(g, s);
    
    g.onload = function () {
      vapiInstance = window.vapiSDK.run({
        apiKey: vapiConfig.apiKey,
        assistant: vapiConfig.assistant,
        config: vapiConfig.buttonConfig,
      });
      
      // Ocultar el botón nativo de Vapi (usaremos el personalizado)
      hideNativeVapiButton();
      
      // Vincular el botón personalizado
      attachCustomButton();
      
    };
    
    g.onerror = function() {
      console.error('❌ Error al cargar SDK');
    };
  })(document, "script");
}

/**
 * Oculta el botón nativo de Vapi
 */
function hideNativeVapiButton() {
  const style = document.createElement('style');
  style.textContent = `
    /* Ocultar el botón nativo de Vapi */
    [id^="vapi-"] {
      display: none !important;
    }
  `;
  document.head.appendChild(style);
}

/**
 * Vincula el botón personalizado con Vapi
 */
function attachCustomButton() {
  // ✅ Usar querySelectorAll para capturar TODOS los botones con la clase
  const vickyButtons = document.querySelectorAll('.vicky-call-btn');
  
  if (vickyButtons.length > 0) {
    vickyButtons.forEach(button => {
      button.addEventListener('click', function(e) {
        e.preventDefault();
        showActionSelector();
      });
    });
    
  } else {
    console.warn('⚠️ No se encontraron botones con clase .vicky-call-btn');
  }
}

function showActionSelector() {
  const modal = document.createElement('div');
  modal.id = 'vicky-action-selector';
  modal.innerHTML = `
    <div style="position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0, 0, 0, 0.75); display: flex; align-items: center; justify-content: center; z-index: 10000; backdrop-filter: blur(8px); animation: fadeIn 0.2s ease;">
      <div style="background: white; border-radius: 24px; padding: 2.5rem; text-align: center; box-shadow: 0 25px 70px rgba(0, 0, 0, 0.25); max-width: 420px; width: 90%; animation: scaleIn 0.3s ease;">
        
        <!-- Header -->
        <img src="img/vicky.png" alt="Vicky" style="width: 100px; height: 100px; border-radius: 50%; object-fit: cover; margin-bottom: 1.5rem; border: 4px solid #2D9CDB; box-shadow: 0 8px 20px rgba(45, 156, 219, 0.3);">
        <h2 style="margin: 0 0 0.5rem 0; color: #1a2a3a; font-size: 1.8rem; font-weight: 700;">¡Hola! Soy Vicky</h2>
        <p style="margin: 0 0 2rem 0; color: #666; font-size: 1rem; line-height: 1.5;">Asesora Comercial de Grupo Real Colombia<br>¿Cómo te gustaría comunicarte?</p>
        
        <!-- Action Buttons -->
        <div style="display: flex; gap: 1rem; margin-bottom: 1rem;">
          <button id="action-chat" style="flex: 1; background: linear-gradient(135deg, #2D9CDB 0%, #1a7bb5 100%); color: white; border: none; padding: 1.2rem 1.5rem; border-radius: 16px; font-size: 1rem; font-weight: 600; cursor: pointer; box-shadow: 0 6px 20px rgba(45, 156, 219, 0.35); transition: all 0.3s ease; display: flex; align-items: center; justify-content: center; gap: 0.6rem;">
            <i class="fas fa-comments" style="font-size: 1.3rem;"></i>
            <span>Chat</span>
          </button>
          <button id="action-call" style="flex: 1; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; padding: 1.2rem 1.5rem; border-radius: 16px; font-size: 1rem; font-weight: 600; cursor: pointer; box-shadow: 0 6px 20px rgba(102, 126, 234, 0.35); transition: all 0.3s ease; display: flex; align-items: center; justify-content: center; gap: 0.6rem;">
            <i class="fas fa-phone" style="font-size: 1.3rem;"></i>
            <span>Llamar</span>
          </button>
        </div>
        
        <button id="action-cancel" style="background: transparent; color: #999; border: none; padding: 0.8rem; width: 100%; font-size: 0.95rem; cursor: pointer; transition: color 0.2s;">
          Cancelar
        </button>
      </div>
    </div>
    
    <style>
      @keyframes fadeIn {
        from { opacity: 0; }
        to { opacity: 1; }
      }
      @keyframes scaleIn {
        from { transform: scale(0.9); opacity: 0; }
        to { transform: scale(1); opacity: 1; }
      }
      #action-chat:hover { transform: translateY(-2px); box-shadow: 0 8px 25px rgba(45, 156, 219, 0.45); }
      #action-call:hover { transform: translateY(-2px); box-shadow: 0 8px 25px rgba(102, 126, 234, 0.45); }
      #action-cancel:hover { color: #666; }
    </style>
  `;
  document.body.appendChild(modal);

  // Event Listeners
  document.getElementById('action-chat').addEventListener('click', () => {
    hideActionSelector();
    openChatModal();
  });

  document.getElementById('action-call').addEventListener('click', () => {
    hideActionSelector();
    startVapiCall();
  });

  document.getElementById('action-cancel').addEventListener('click', hideActionSelector);
  
  // Cerrar al hacer click fuera
  modal.addEventListener('click', (e) => {
    if (e.target.id === 'vicky-action-selector') {
      hideActionSelector();
    }
  });
}

function hideActionSelector() {
  const modal = document.getElementById('vicky-action-selector');
  if (modal) modal.remove();
}

function startVapiCall() {
  if (vapiInstance) {
    try {
      vapiInstance.start(vapiConfig.assistant);
      showCallModal();
    } catch (error) {
      console.error('Error al iniciar llamada:', error);
      alert('No se pudo iniciar la llamada. Por favor, intenta de nuevo.');
    }
  } else {
    console.warn('⚠️ Vapi SDK aún no está listo');
    alert('El asistente está cargando. Por favor, espera un momento.');
  }
}

/**
 * Crea y muestra el modal de llamada
 */
function showCallModal() {
  // Crear el modal
  const modal = document.createElement('div');
  modal.id = 'vicky-call-modal';
  modal.innerHTML = `
    <div style="position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0, 0, 0, 0.8); display: flex; align-items: center; justify-content: center; z-index: 10000; backdrop-filter: blur(5px);">
      <div style="background: white; border-radius: 20px; padding: 2rem; text-align: center; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3); max-width: 400px; width: 90%;">
        <img src="img/vicky.png" alt="Vicky" style="width: 120px; height: 120px; border-radius: 50%; object-fit: cover; margin-bottom: 1.5rem; border: 4px solid #667eea;">
        <h2 style="margin: 0 0 0.5rem 0; color: #333; font-size: 1.5rem;">Llamada en curso...</h2>
        <p style="margin: 0 0 2rem 0; color: #666; font-size: 1rem;">Asesora Comercial GRC</p>
        <button id="hang-up-btn" style="background: linear-gradient(135deg, #ff4757 0%, #d63031 100%); color: white; border: none; padding: 1rem 2.5rem; border-radius: 50px; font-size: 1.1rem; cursor: pointer; box-shadow: 0 4px 15px rgba(255, 71, 87, 0.4); transition: all 0.3s ease; display: flex; align-items: center; gap: 0.5rem; margin: 0 auto;">
          <i class="fas fa-phone-slash"></i> Colgar
        </button>
      </div>
    </div>
  `;
  document.body.appendChild(modal);

  // Evento para colgar
  document.getElementById('hang-up-btn').addEventListener('click', function() {
    if (vapiInstance) {
      vapiInstance.stop();
    }
    hideCallModal();
  });
}

/**
 * Oculta y elimina el modal de llamada
 */
function hideCallModal() {
  const modal = document.getElementById('vicky-call-modal');
  if (modal) {
    modal.remove();
  }
}

// Inicializar cuando el DOM esté listo
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initVapi);
} else {
  initVapi();
}

/**
 * ========================================
 * FUNCIONES DEL CHAT
 * ========================================
 */

/**
 * Genera un session_id único
 */
function generateSessionId() {
  const timestamp = Date.now();
  return `session-${timestamp}`;
}

/**
 * Abre el modal de chat
 */
function openChatModal() {
  // Generar session_id si no existe
  if (!chatConfig.sessionId) {
    chatConfig.sessionId = generateSessionId();
  }
  
  chatState.isOpen = true;
  chatState.messages = [];
  
  const modal = document.createElement('div');
  modal.id = 'vicky-chat-modal';
  modal.innerHTML = `
    <div style="position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0, 0, 0, 0.75); display: flex; align-items: center; justify-content: center; z-index: 10000; backdrop-filter: blur(8px); animation: fadeIn 0.2s ease;">
      <div style="background: white; border-radius: 24px; box-shadow: 0 25px 70px rgba(0, 0, 0, 0.3); max-width: 450px; width: 90%; max-height: 90vh; display: flex; flex-direction: column; overflow: hidden; animation: slideUp 0.3s ease;">
        
        <!-- Header -->
        <div style="background: linear-gradient(135deg, #1a2a3a 0%, #2D9CDB 100%); padding: 1.5rem; display: flex; align-items: center; justify-content: space-between; border-radius: 24px 24px 0 0;">
          <div style="display: flex; align-items: center; gap: 1rem;">
            <img src="img/vicky.png" alt="Vicky" style="width: 50px; height: 50px; border-radius: 50%; border: 3px solid white; object-fit: cover;">
            <div>
              <h3 style="margin: 0; color: white; font-size: 1.2rem; font-weight: 600;">Vicky</h3>
              <p style="margin: 0; color: rgba(255,255,255,0.8); font-size: 0.85rem;">Asesora Comercial GRC</p>
            </div>
          </div>
          <div style="display: flex; gap: 0.5rem;">
            <button id="chat-reset-btn" title="Reiniciar conversación" style="background: rgba(255,255,255,0.2); border: none; color: white; width: 38px; height: 38px; border-radius: 50%; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.2s;">
              <i class="fas fa-redo-alt"></i>
            </button>
            <button id="chat-close-btn" title="Cerrar chat" style="background: rgba(255,255,255,0.2); border: none; color: white; width: 38px; height: 38px; border-radius: 50%; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.2s;">
              <i class="fas fa-times"></i>
            </button>
          </div>
        </div>
        
        <!-- Messages Area -->
        <div id="chat-messages" style="flex: 1; padding: 1.5rem; overflow-y: auto; background: #f5f7fa; display: flex; flex-direction: column; gap: 1rem; min-height: 400px; max-height: 500px;">
          <!-- Mensaje de bienvenida -->
          <div style="display: flex; gap: 0.8rem; animation: slideIn 0.3s ease;">
            <img src="img/vicky.png" alt="Vicky" style="width: 36px; height: 36px; border-radius: 50%; object-fit: cover; align-self: flex-end;">
            <div style="background: white; padding: 0.9rem 1.2rem; border-radius: 18px 18px 18px 4px; max-width: 75%; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">
              <p style="margin: 0; color: #333; font-size: 0.95rem; line-height: 1.5;">¡Hola! Soy Vicky de Grupo Real Colombia. ¿En qué puedo ayudarte hoy? 😊</p>
            </div>
          </div>
        </div>
        
        <!-- Input Area -->
        <div style="padding: 1.2rem; background: white; border-top: 1px solid #e5e7eb; border-radius: 0 0 24px 24px;">
          <div style="display: flex; gap: 0.8rem; align-items: center;">
            <input 
              type="text" 
              id="chat-input" 
              placeholder="Escribe tu mensaje..."
              style="flex: 1; padding: 0.9rem 1.2rem; border: 2px solid #e5e7eb; border-radius: 24px; font-size: 0.95rem; outline: none; transition: all 0.2s; font-family: 'Poppins', sans-serif;"
              onkeypress="if(event.key === 'Enter') document.getElementById('chat-send-btn').click();"
            />
            <button 
              id="chat-send-btn"
              style="background: linear-gradient(135deg, #2D9CDB 0%, #1a7bb5 100%); color: white; border: none; width: 48px; height: 48px; border-radius: 50%; cursor: pointer; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 12px rgba(45, 156, 219, 0.3); transition: all 0.2s;"
            >
              <i class="fas fa-paper-plane"></i>
            </button>
          </div>
        </div>
      </div>
    </div>
    
    <style>
      @keyframes slideUp {
        from { transform: translateY(30px); opacity: 0; }
        to { transform: translateY(0); opacity: 1; }
      }
      @keyframes slideIn {
        from { transform: translateX(-20px); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
      }
      #chat-input:focus {
        border-color: #2D9CDB;
        box-shadow: 0 0 0 3px rgba(45, 156, 219, 0.1);
      }
      #chat-send-btn:hover {
        transform: scale(1.05);
        box-shadow: 0 6px 16px rgba(45, 156, 219, 0.4);
      }
      #chat-reset-btn:hover, #chat-close-btn:hover {
        background: rgba(255,255,255,0.3);
        transform: scale(1.05);
      }
      #chat-messages::-webkit-scrollbar {
        width: 6px;
      }
      #chat-messages::-webkit-scrollbar-track {
        background: transparent;
      }
      #chat-messages::-webkit-scrollbar-thumb {
        background: #cbd5e0;
        border-radius: 10px;
      }
      #chat-messages::-webkit-scrollbar-thumb:hover {
        background: #a0aec0;
      }
    </style>
  `;
  document.body.appendChild(modal);

  // Event Listeners
  document.getElementById('chat-send-btn').addEventListener('click', sendChatMessage);
  document.getElementById('chat-close-btn').addEventListener('click', closeChatModal);
  document.getElementById('chat-reset-btn').addEventListener('click', resetChatConversation);
  
  // Focus en el input
  setTimeout(() => {
    document.getElementById('chat-input').focus();
  }, 300);
}

/**
 * Cierra el modal de chat
 */
function closeChatModal() {
  const modal = document.getElementById('vicky-chat-modal');
  if (modal) modal.remove();
  chatState.isOpen = false;
}

/**
 * Reinicia la conversación
 */
function resetChatConversation() {
  if (confirm('¿Estás seguro de que quieres reiniciar la conversación?')) {
    chatConfig.sessionId = generateSessionId();
    chatState.messages = [];
    
    const messagesContainer = document.getElementById('chat-messages');
    if (messagesContainer) {
      messagesContainer.innerHTML = `
        <div style="display: flex; gap: 0.8rem; animation: slideIn 0.3s ease;">
          <img src="img/vicky.png" alt="Vicky" style="width: 36px; height: 36px; border-radius: 50%; object-fit: cover; align-self: flex-end;">
          <div style="background: white; padding: 0.9rem 1.2rem; border-radius: 18px 18px 18px 4px; max-width: 75%; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">
            <p style="margin: 0; color: #333; font-size: 0.95rem; line-height: 1.5;">¡Hola! Soy Vicky de Grupo Real Colombia. ¿En qué puedo ayudarte hoy? 😊</p>
          </div>
        </div>
      `;
    }
  }
}

/**
 * Envía un mensaje al chat
 */
async function sendChatMessage() {
  const input = document.getElementById('chat-input');
  const message = input.value.trim();
  
  if (!message || chatState.isLoading) return;
  
  // Limpiar input
  input.value = '';
  
  // Agregar mensaje del usuario al UI
  addMessageToUI(message, 'user');
  
  // Mostrar indicador de escritura
  showTypingIndicator();
  
  chatState.isLoading = true;
  
  try {
    const response = await fetch(chatConfig.endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        session_id: chatConfig.sessionId,
        message: message,
        assistant_id: chatConfig.assistantId,
      }),
    });
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    
    // Remover indicador de escritura
    removeTypingIndicator();
    
    // Agregar respuesta de Vicky al UI
    addMessageToUI(data.response, 'assistant');
    
  } catch (error) {
    console.error('❌ Error al enviar mensaje:', error);
    removeTypingIndicator();
    addMessageToUI('Dame un momento por favor', 'assistant', false);
  } finally {
    chatState.isLoading = false;
    input.focus();
  }
}

/**
 * Agrega un mensaje al UI del chat
 */
function addMessageToUI(message, sender, isError = false) {
  const messagesContainer = document.getElementById('chat-messages');
  if (!messagesContainer) return;
  
  const messageDiv = document.createElement('div');
  
  if (sender === 'user') {
    messageDiv.innerHTML = `
      <div style="display: flex; justify-content: flex-end; animation: slideIn 0.3s ease;">
        <div style="background: linear-gradient(135deg, #2D9CDB 0%, #1a7bb5 100%); color: white; padding: 0.9rem 1.2rem; border-radius: 18px 18px 4px 18px; max-width: 75%; box-shadow: 0 2px 8px rgba(45, 156, 219, 0.2);">
          <div style="margin: 0; font-size: 0.95rem; line-height: 1.5;">${escapeHtml(message)}</div>
        </div>
      </div>
    `;
  } else {
    const bgColor = isError ? '#fee2e2' : 'white';
    const textColor = isError ? '#991b1b' : '#333';
    
    messageDiv.innerHTML = `
      <div style="display: flex; gap: 0.8rem; animation: slideIn 0.3s ease;">
        <img src="img/vicky.png" alt="Vicky" style="width: 36px; height: 36px; border-radius: 50%; object-fit: cover; align-self: flex-end;">
        <div style="background: ${bgColor}; padding: 0.9rem 1.2rem; border-radius: 18px 18px 18px 4px; max-width: 75%; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">
          <div style="margin: 0; color: ${textColor}; font-size: 0.95rem; line-height: 1.5;">${escapeHtml(message)}</div>
        </div>
      </div>
    `;
  }
  
  messagesContainer.appendChild(messageDiv);
  
  // Scroll al último mensaje
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

/**
 * Muestra indicador de escritura
 */
function showTypingIndicator() {
  const messagesContainer = document.getElementById('chat-messages');
  if (!messagesContainer) return;
  
  const typingDiv = document.createElement('div');
  typingDiv.id = 'typing-indicator';
  typingDiv.innerHTML = `
    <div style="display: flex; gap: 0.8rem; animation: slideIn 0.3s ease;">
      <img src="img/vicky.png" alt="Vicky" style="width: 36px; height: 36px; border-radius: 50%; object-fit: cover; align-self: flex-end;">
      <div style="background: white; padding: 0.9rem 1.2rem; border-radius: 18px 18px 18px 4px; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">
        <div style="display: flex; gap: 4px; align-items: center;">
          <div style="width: 8px; height: 8px; background: #cbd5e0; border-radius: 50%; animation: bounce 1.4s infinite;"></div>
          <div style="width: 8px; height: 8px; background: #cbd5e0; border-radius: 50%; animation: bounce 1.4s infinite 0.2s;"></div>
          <div style="width: 8px; height: 8px; background: #cbd5e0; border-radius: 50%; animation: bounce 1.4s infinite 0.4s;"></div>
        </div>
      </div>
    </div>
    <style>
      @keyframes bounce {
        0%, 60%, 100% { transform: translateY(0); }
        30% { transform: translateY(-8px); }
      }
    </style>
  `;
  
  messagesContainer.appendChild(typingDiv);
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

/**
 * Remueve el indicador de escritura
 */
function removeTypingIndicator() {
  const indicator = document.getElementById('typing-indicator');
  if (indicator) indicator.remove();
}

/**
 * Escapa HTML para prevenir XSS
 */
function escapeHtml(text) {
  if (!text) return '';
  
  // 1. Escapar HTML peligroso primero
  const div = document.createElement('div');
  div.textContent = text;
  let safe = div.innerHTML;
  
  // 2. Convertir Markdown a HTML
  safe = safe
    // Negritas: **texto**
    .replace(/\*\*([^\*\n]+)\*\*/g, '<strong>$1</strong>')
    
    // Cursivas: *texto* (evitar conflicto con listas)
    .replace(/(?<!\*)\*(?!\*)([^\*\n]+)\*(?!\*)/g, '<em>$1</em>')
    
    // Saltos de línea (doble salto = párrafo nuevo)
    .replace(/\n\n/g, '</p><p style="margin: 0.5rem 0;">')
    .replace(/\n/g, '<br>')
    
    // Listas con viñetas: * item o • item
    .replace(/^[•\*]\s+(.+)$/gm, '<li>$1</li>')
    
    // Links: [texto](url)
    .replace(/\[([^\]]+)\]\(([^\)]+)\)/g, 
      '<a href="$2" target="_blank" rel="noopener noreferrer" style="color: #2D9CDB; text-decoration: underline;">$1</a>');
  
  // 3. Envolver listas en <ul>
  if (safe.includes('<li>')) {
    safe = safe.replace(/(<li>.*?<\/li>\s*)+/gs, (match) => {
      return `<ul style="margin: 0.5rem 0; padding-left: 1.5rem; list-style-type: disc;">${match}</ul>`;
    });
  }
  
  // 4. Envolver en <p> si no hay párrafos
  if (!safe.includes('<p>') && !safe.includes('<ul>')) {
    safe = `<p style="margin: 0;">${safe}</p>`;
  }
  
  return safe;
}