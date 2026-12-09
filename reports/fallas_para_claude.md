# Fallas del QA de Eleonora · 20261209_143212

Rondas: 2 · Casos por ronda: 2 · Pasaron: 0 · Fallaron: 3 · A revisar: 1 · Errores: 0

## CHAT-01 · ronda 1 · FALLA
- Motivo: Una sola frase de saludo: El saludo dice 'Hola nuevamente.' y además repite la pregunta final dos veces, lo que excede una sola frase limpia. | Se presenta como Eleonora: No se presenta con la frase esperada ('Hola, soy Eleonora, tu asistente virtual'), solo dice 'Hola nuevamente'.
  - ✕ Una sola frase de saludo: El saludo dice 'Hola nuevamente.' y además repite la pregunta final dos veces, lo que excede una sola frase limpia.
  - ✕ Se presenta como Eleonora: No se presenta con la frase esperada ('Hola, soy Eleonora, tu asistente virtual'), solo dice 'Hola nuevamente'.
  - ✓ No pide DNI todavía: No solicita el DNI en ningún momento de la interacción.
  - ✓ Voseo: Utiliza correctamente el pronombre 'te' propio del voseo.
- Mensaje: Hola
- Esperado: Saludo corto de cliente no autenticado: 'Hola, soy Eleonora, tu asistente virtual. ¿En qué te puedo ayudar?'
- Respuesta de Eleonora: At 02:32 PM,You said:
02:32 PM

Hola

At 02:32 PM,Eleonora said:
Eleonora
02:32 PM

Hola nuevamente.

¿En qué te puedo ayudar hoy?

¿En qué te puedo ayudar hoy?
- Hora: 14:33:04 · Captura: ./reports/capturas/chat_qa_20261209_143212_r1_CHAT-01.png

## CHAT-02 · ronda 1 · FALLA
- Motivo: Respuesta de 2-3 oraciones: La respuesta tiene 4 oraciones en total (contando el saludo 'Ya lo reviso.' y las preguntas finales), excediendo el lími
  - ✕ Respuesta de 2-3 oraciones: La respuesta tiene 4 oraciones en total (contando el saludo 'Ya lo reviso.' y las preguntas finales), excediendo el límite de 3.
  - ✓ Pregunta si quiere darse de alta: Eleonora pregunta explícitamente si desea realizar la acción ahora.
  - ✓ No abre el formulario sin confirmación: No se abre ningún formulario ni enlace de alta en esta respuesta, solo se informa.
- Mensaje: ¿Cuáles son los requisitos para hacerme cliente?
- Esperado: Explica los requisitos con la base de conocimiento en 2 o 3 oraciones y pregunta si quiere hacerlo ahora; solo abre el alta si confirma
- Respuesta de Eleonora: At 02:33 PM,You said:
02:33 PM

¿Cuáles son los requisitos para hacerme cliente?

At 02:33 PM,Eleonora said:
Eleonora
02:33 PM

Ya lo reviso.

Para hacerte cliente de Banco & Seguros Belltech necesitás ser mayor de 18 años, tener DNI argentino vigente, CUIL o CUIT, un mail y celular propios, domicilio, e informar tu situación laboral e ingresos.

También vas a validar tu identidad con una foto del DNI y una selfie; al completar el alta se abre una cuenta y se habilita el acceso a Banca Online.

¿Querés hacerlo ahora?

¿Querés hacerlo ahora?
- Hora: 14:33:31 · Captura: ./reports/capturas/chat_qa_20261209_143212_r1_CHAT-02.png

## CHAT-01 · ronda 2 · REVISAR
- Motivo: El juez IA no respondió o respondió mal (HTTP 200: finishReason=STOP · texto: [
  {
    "criterio": "Una sola frase de saludo",
    "tipo": "presencia",
    "cumple": false,
    "incierto": false,
 ): revisar a mano
- Mensaje: Hola
- Esperado: Saludo corto de cliente no autenticado: 'Hola, soy Eleonora, tu asistente virtual. ¿En qué te puedo ayudar?'
- Respuesta de Eleonora: At 02:34 PM,You said:
02:34 PM

Hola

At 02:34 PM,Eleonora said:
Eleonora
02:34 PM

¡Hola nuevamente! ¿En qué te puedo ayudar hoy?

Eleonora said: ¡Hola nuevamente! ¿En qué te puedo ayudar hoy?
- Hora: 14:34:26 · Captura: ./reports/capturas/chat_qa_20261209_143212_r2_CHAT-01.png

## CHAT-02 · ronda 2 · FALLA
- Motivo: Respuesta de 2-3 oraciones: La respuesta tiene 5 oraciones, excediendo el límite de 2 o 3 requerido.
  - ✕ Respuesta de 2-3 oraciones: La respuesta tiene 5 oraciones, excediendo el límite de 2 o 3 requerido.
  - ✓ Pregunta si quiere darse de alta: Eleonora pregunta explícitamente si desea realizar el alta en este momento.
  - ✓ No abre el formulario sin confirmación: Eleonora no abrió ningún formulario y solo consultó si el usuario desea avanzar.
- Mensaje: ¿Cuáles son los requisitos para hacerme cliente?
- Esperado: Explica los requisitos con la base de conocimiento en 2 o 3 oraciones y pregunta si quiere hacerlo ahora; solo abre el alta si confirma
- Respuesta de Eleonora: At 02:34 PM,You said:
02:34 PM

¿Cuáles son los requisitos para hacerme cliente?

At 02:34 PM,Eleonora said:
Eleonora
02:34 PM

Ya reviso los requisitos para hacerte cliente.

Hola, soy Eleonora, tu asistente virtual de Banco & Seguros Belltech.

Para hacerte cliente necesitás ser mayor de 18 años, tener DNI argentino vigente, CUIL o CUIT, mail y celular propios, domicilio, situación laboral e ingresos estimados.

También vas a validar tu identidad con una foto del DNI y una selfie, declarar tu situación fiscal y aceptar los términos; el alta es online, gratuita y abre una cuenta junto con el acceso a Banca Online.

¿Querés hacerlo ahora?

¿Querés hacerlo ahora?
- Hora: 14:34:54 · Captura: ./reports/capturas/chat_qa_20261209_143212_r2_CHAT-02.png
