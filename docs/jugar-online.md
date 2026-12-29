# Jugar online

Una persona hostea desde su computadora y las demás entran por internet desde
el navegador. Son hasta **8 personas por campaña**, contando a quien hostea.

1. Abrir Nat20 y entrar a `http://127.0.0.1:8020/anfitrion.html`.
2. Elegir un nombre de usuario, ponerle nombre a la campaña y tocar **Crear y abrir partida**.
   Las veces siguientes, **Abrir partida** en esa campaña.
   La primera vez baja un programa de 56 MB.
3. **Copiar link** y mandarlo a los amigos. Cada uno crea su usuario y contraseña.
4. **Entrar a la partida** para jugar también.
5. Al terminar, **Cerrar partida**: el link deja de andar. La próxima vez es otro.

La computadora que hostea tiene que seguir prendida y con Nat20 abierto.
Usuarios, personajes y campañas quedan guardados en ella; si otro día hostea
otra persona, es otra partida, con sus propios usuarios.

| | Quien hostea | Máster | Jugador |
|---|---|---|---|
| Abrir y cerrar la partida, dar otra contraseña | sí | no | no |
| Sacar gente, elegir máster | sí | sí | no |
| Notas, PG y estados de todos, ver tiradas secretas | si es máster | sí | no |
| Su personaje, dados y chat | sí | sí | sí |

## Conexión

Usa un [túnel rápido de Cloudflare](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/):
gratis, sin cuenta y sin tocar el router. Cloudflare lo ofrece para pruebas y
no garantiza que esté siempre disponible. `cloudflared` se baja en una versión
fija (`sala_tunel.py`) y no se ejecuta si su SHA-256 no coincide.

## Seguridad

* El túnel llega solo al puerto de la sala (8021 o el siguiente libre). La
  aplicación de siempre (8020) no queda en internet.
* `sala_app.py` está cerrada por defecto: sin sesión solo se ve la entrada, y de
  la interfaz publica únicamente `RUTAS_PRESTADAS`. Una ruta nueva de Nat20 no
  aparece en la sala hasta sumarla a esa lista.
* Contraseñas con scrypt; sesiones en memoria con cookie `HttpOnly`,
  `Secure` y `SameSite=Strict`; frenos a los intentos repetidos; se revisan
  `Host` y `Origin`; tope de 3 MB por pedido y 20 personajes por persona.
* El panel (`/v1/sala…`) solo contesta a la propia computadora.
* Los dados se tiran en el servidor.

## Para programar

`sala_datos.py` (lo guardado, `sala.json`), `sala.py` (reglas y permisos),
`sala_app.py` (lo que se publica), `sala_tunel.py`, `sala_host.py` (panel),
`web_sala/` y `web/anfitrion.*`. Las novedades llegan por `GET /sala/estado?desde=N`,
que espera hasta 20 segundos: estos túneles no admiten Server-Sent Events.

Falta: el combate con mapa.
