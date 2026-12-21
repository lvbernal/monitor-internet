# Monitor de conexión de EMCALI

Registra los cortes de internet y su duración, y muestra el historial en un panel web local. El panel incluye la disponibilidad, el tiempo monitoreado y el tiempo sin conexión para las últimas 24 horas, 7 días o 30 días.

## Ejecutar en la terminal

Necesitas Python 3 y un navegador. El monitor utiliza SQLite, incluido con Python, y funciona sin instalar paquetes adicionales.

Desde la carpeta del proyecto, ejecuta el monitor.

```sh
python3 monitor.py
```

Abre el [panel de monitoreo](http://127.0.0.1:8765/). Puedes cerrar el navegador y el monitor seguirá tomando mediciones. Para detener esta ejecución, presiona `Ctrl+C` en la terminal.

Si el servicio ya está activo, puedes usar el mismo panel directamente. Para volver a ejecutar el monitor en la terminal, detén primero el servicio con `systemctl --user stop emcali-monitor.service`.

## Instalar como servicio

En Linux con systemd 251 o posterior, puedes instalar el monitor como servicio de usuario. `systemctl` enlaza el archivo `emcali-monitor.service` y el servicio usa la carpeta del archivo enlazado para encontrar `monitor.py`. Puedes instalarlo desde cualquier carpeta donde tengas el proyecto.

Detén cualquier ejecución en la terminal y, desde la carpeta del proyecto, instala e inicia el servicio.

```sh
systemctl --user enable --now "$PWD/emcali-monitor.service"
systemctl --user status emcali-monitor.service
```

Si vas a mover el proyecto, retira primero el servicio con el comando de la sección siguiente. Después vuelve a instalarlo desde la nueva carpeta. Mueve también `connectivity.sqlite3` para conservar el historial.

Para que el monitor arranque al encender el equipo y siga funcionando después de cerrar sesión, habilita *linger* para tu cuenta. El sistema puede pedir autorización de administrador.

```sh
loginctl enable-linger "$USER"
```

Consulta los registros del servicio o reinícialo después de editar el código o el panel.

```sh
journalctl --user -u emcali-monitor.service
systemctl --user restart emcali-monitor.service
```

## Retirar el servicio

El siguiente comando detiene el monitor, desactiva su inicio automático y elimina los enlaces que se crearon al instalarlo. El proyecto y el historial se conservan.

```sh
systemctl --user disable --now emcali-monitor.service
```

Si habilitaste *linger* únicamente para este monitor, también puedes revertir ese ajuste. Este cambio se aplica a toda tu cuenta de usuario.

```sh
loginctl disable-linger "$USER"
```

## Cómo se mide la conexión

Cada 10 segundos, el monitor intenta conectarse a `1.1.1.1:443` y `8.8.8.8:443`. Si alguno responde, registra el estado **Con conexión**. Si ambos intentos fallan, registra el inicio de un corte. La duración se estima a partir de las mediciones.

Mantén el equipo encendido y despierto para obtener mediciones continuas. Los periodos de suspensión o apagado aparecen como **Sin monitoreo**. El historial se guarda en `connectivity.sqlite3` dentro de la carpeta del proyecto.
