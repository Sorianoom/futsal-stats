# Plan · App de gestión deportiva para fútbol sala

Hitos del proyecto. Cada uno tiene una prueba de aceptación: no se marca hasta que la prueba pasa.
Marca la casilla (`- [x]`) en el commit que lo termina. VBrain lee este fichero para mostrar el avance.

Detalle técnico por fases y decisiones cerradas: `docs/plan.md`. Estado del día a día y pendientes:
`docs/estado.md`. Reglas del Fantasy: `docs/fantasy.md`.

## Hecho

- [x] M1 · Andamiaje: `backend/` (FastAPI, Python 3.13, uv) y `frontend/` (Next 16 export estático, Yarn 4), Docker Compose para la BD y CI — prueba: `pytest`, `yarn build` y `GET /health` en verde, también en la CI
- [x] M2 · Lógica pura de tramos y minutos (`domain/stints/`) en Python y TS con fixtures compartidos — prueba: los dos lados pasan los mismos casos de `shared/fixtures/` con cobertura ≥ 95 %
- [x] M3 · Lógica pura de puntos disciplinarios y convocatoria (`domain/points/`) según el régimen interno — prueba: tests del saldo semanal, 4 leves → grave, diferidos, exclusiones y convocatoria (10 + 2 porteros + 4 titulares) en verde
- [x] M4 · Base de datos, auth y plantilla: modelos, Alembic, seed del catálogo, JWT + refresco en cookie, roles e invitaciones — prueba: `alembic upgrade head` en limpio y tests de integración de login, roles y plantilla en verde
- [x] M5 · API de puntos y partidos con `POST /matches/{id}/sync` idempotente — prueba: reenviar el mismo lote no duplica eventos (test de integración)
- [x] M6 · UI de plantilla, puntos, convocatoria y entrenamientos (iPad horizontal) — prueba: el entrenador registra una falta y una asistencia y la convocatoria semanal se recalcula en pantalla
- [x] M7 · Partido en vivo: cronómetro que sobrevive a recargas, cambios, goles con detalle, roja, deshacer y corrección posterior — prueba: un partido completo anotado desde el iPad da minutos y marcador correctos
- [x] M8 · Offline-first: cola en IndexedDB, service worker, reintentos y Wake Lock — prueba: anotar con el modo avión activado y que al volver la red todo se sincroniza sin duplicados
- [x] M9 · Estadísticas: minutos, tablas por partido y temporada, nota de 1 a 10, MVP — prueba: la pestaña Estadísticas cuadra con los eventos del partido del 22-nov
- [x] M10 · Despliegue y endurecimiento: Vercel (fra1) + Neon, sesiones de refresco rotativas, limitador de login en la BD, CSP, caché de lecturas — prueba: la app en producción responde con `x-vercel-id` en fra1 y el login se bloquea tras los intentos fallidos
- [x] M11 · Fantasy del equipo (pasos 1-5): cuentas de jugador, liga, alineaciones con capitán, mercado diario, cláusulas, bloqueo al empezar el partido y jornada en la pista — prueba: la jornada del 22-nov se cierra en producción con puntos y cobros coherentes con `docs/fantasy.md`
- [x] M12 · Listo para enseñar: README en inglés con capturas, licencia MIT y demo pública en GitHub Pages con una temporada simulada — prueba: alguien de fuera abre la demo, entra como entrenador o jugador y arranca el proyecto en local siguiendo el README

## Pendiente

- [ ] M13 · Comprobado en partidos reales: convocatoria al empezar, traspasar/borrar estadísticas, nota y «Parada», caché del detalle y cambio de fecha — prueba: un partido oficial jugado en el iPad sin minutos mal cogidos ni anotaciones perdidas, apuntado en `docs/estado.md`
- [ ] M14 · Fantasy comprobado en producción: invitación, sobres, alineación con capitán, pujas, cláusulas y cierre de una jornada oficial — prueba: una jornada oficial se cierra sola en producción sin tener que lanzar `resettle-round`
- [ ] M15 · Cabos sueltos de seguridad y calidad: rotar la contraseña de `neondb_owner`, comprobar `x-real-ip` en producción, tests de `mvp-dialog` y `match-options-menu`, localizar el test inestable del frontend — prueba: contraseña rotada, los tests nuevos en la CI y tres ejecuciones seguidas de la suite del frontend en verde
- [ ] M16 · Recalibrar la nota y los puntos con 3-4 partidos más — prueba: pesos revisados en `docs/fantasy.md` y la escala acordada (flojo ≈ 5, normal ≈ 7, bueno ≈ 9) se cumple en los partidos jugados
- [ ] M17 · Segunda fase del Fantasy (alcance por decidir con Mario) — prueba: alcance escrito en `docs/fantasy.md` y la primera funcionalidad de esa fase en producción
