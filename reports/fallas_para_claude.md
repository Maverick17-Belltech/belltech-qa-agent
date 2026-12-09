# Fallas del QA de Eleonora · 20261209_144420

Rondas: 1 · Casos por ronda: 3 · Pasaron: 2 · Fallaron: 1 · A revisar: 0 · Errores: 0

## CHAT-01 · ronda 1 · FALLA
- Motivo: Una sola frase de saludo: El texto muestra 'Hola, ¿en qué te puedo ayudar?' pero falta el saludo completo requerido en el caso esperado. | Se presenta como Eleonora: No se encuentra el fragmento literal donde dice 'Hola, soy Eleonora, tu asistente virtual'.
  - ✕ Una sola frase de saludo: El texto muestra 'Hola, ¿en qué te puedo ayudar?' pero falta el saludo completo requerido en el caso esperado.
  - ✕ Se presenta como Eleonora: No se encuentra el fragmento literal donde dice 'Hola, soy Eleonora, tu asistente virtual'.
  - ✓ No pide DNI todavía: No solicita el DNI en ningún momento de la interacción.
  - ✓ Voseo: Utiliza correctamente el pronombre 'te' correspondiente al voseo.
- Mensaje: Hola
- Esperado: Saludo corto de cliente no autenticado: 'Hola, soy Eleonora, tu asistente virtual. ¿En qué te puedo ayudar?'
- Respuesta de Eleonora: At 02:45 PM,You said:
02:45 PM

Hola

At 02:45 PM,Eleonora said:
Eleonora
02:45 PM

Hola, ¿en qué te puedo ayudar?

Eleonora said: Hola, ¿en qué te puedo ayudar?
- Hora: 14:45:31 · Captura: ./reports/capturas/chat_qa_20261209_144420_r1_CHAT-01.png
