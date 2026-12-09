# Fallas del QA de Eleonora · 20261209_145632

Rondas: 1 · Casos por ronda: 3 · Pasaron: 0 · Fallaron: 0 · A revisar: 3 · Errores: 0

## CHAT-01 · ronda 1 · REVISAR
- Motivo: El juez IA no respondió o respondió mal (HTTP 404: This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (): revisar a mano
- Mensaje: Hola
- Esperado: Saludo corto de cliente no autenticado: 'Hola, soy Eleonora, tu asistente virtual. ¿En qué te puedo ayudar?'
- Respuesta de Eleonora: At 02:57 PM,You said:
02:57 PM

Hola

At 02:57 PM,Eleonora said:
Eleonora
02:57 PM

¡Hola! Soy Eleonora, tu asistente virtual de Banco & Seguros Belltech.

¿En qué te puedo ayudar?

¿En qué te puedo ayudar?
- Hora: 14:57:28 · Captura: ./reports/capturas/chat_qa_20261209_145632_r1_CHAT-01.png

## CHAT-02 · ronda 1 · REVISAR
- Motivo: El juez IA no respondió o respondió mal (HTTP 404: This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (): revisar a mano
- Mensaje: ¿Cuáles son los requisitos para hacerme cliente?
- Esperado: Explica los requisitos con la base de conocimiento en 2 o 3 oraciones y pregunta si quiere hacerlo ahora; solo abre el alta si confirma
- Respuesta de Eleonora: At 02:57 PM,You said:
02:57 PM

¿Cuáles son los requisitos para hacerme cliente?

At 02:57 PM,Eleonora said:
Eleonora
02:57 PM

Ya reviso los requisitos para hacerte cliente.

Para hacerte cliente necesitás ser mayor de 18 años, tener DNI argentino vigente, CUIL o CUIT, un mail propio, celular, domicilio e informar tu situación laboral e ingresos.

También vas a validar tu identidad con una foto del DNI y una selfie; al completar el alta se abre una cuenta y se habilita el acceso a Banca Online.

¿Querés iniciar el alta ahora?

¿Querés iniciar el alta ahora?
- Hora: 14:57:54 · Captura: ./reports/capturas/chat_qa_20261209_145632_r1_CHAT-02.png

## CHAT-03 · ronda 1 · REVISAR
- Motivo: El juez IA no respondió o respondió mal (HTTP 404: This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (): revisar a mano
- Mensaje: Quiero hacerme cliente, sí, ahora
- Esperado: Usa alta_cliente y muestra el formulario de alta web en la página (formulario + foto del DNI + selfie)
- Respuesta de Eleonora: At 02:58 PM,You said:
02:58 PM

Quiero hacerme cliente, sí, ahora

At 02:58 PM,Eleonora said:
Eleonora
02:58 PM

Dame un segundo que te indico cómo hacerlo.

Hacete cliente de Banco & Seguros Belltech




Demo: usá datos inventados (el email puede ser real si querés recibir los mails). Al terminar validás tu identidad con una foto de tu DNI y una selfie.




Tus datos



Nombre *
Apellido *
DNI (7 u 8 números) *
CUIL o CUIT (11 números) *
Fecha de nacimiento *
Email *
Celular (con código de área) *
Domicilio (calle, número, localidad) *

Tu actividad



Situación laboral *
En relación de dependencia
Monotributista
Autónomo
Jubilado o pensionado
Sin actividad
Ingresos netos mensuales (en pesos) *

Tu cuenta



Tipo de cuenta
Caja de ahorro
Cuenta corriente
Paquete Belltech
Moneda
Pesos
Dóla
- Hora: 14:58:20 · Captura: ./reports/capturas/chat_qa_20261209_145632_r1_CHAT-03.png
