# EMCALI Connectivity Monitor

This monitor records internet connectivity and shows a timeline and outage durations in a local browser dashboard. It uses Python 3 and SQLite with no packages to install.

## Run the monitor

From this directory, run `python3 monitor.py` and open [the dashboard](http://127.0.0.1:8765). Closing the browser leaves monitoring running. Use `Ctrl+C` to stop a foreground run.

On Linux with systemd 251 or later, stop any foreground run before enabling the supplied user service. The service uses the linked unit file's directory to find `monitor.py`.

```sh
systemctl --user enable --now "$PWD/emcali-monitor.service"
systemctl --user status emcali-monitor.service
```

To relocate the checkout, run `systemctl --user disable --now emcali-monitor.service` before moving it, then enable the service again from the new directory. Move `connectivity.sqlite3` with the checkout to keep the history.

To start at boot and keep running after logout, enable lingering for your user with `loginctl enable-linger "$USER"`. The system may require administrator authorization. Keep this computer powered on and awake for continuous measurements.

Use `journalctl --user -u emcali-monitor.service` to see service logs. Use `systemctl --user restart emcali-monitor.service` to load Python or dashboard changes.

## How it measures outages

- Every ten seconds, the monitor attempts TCP connections to `1.1.1.1:443` and `8.8.8.8:443` in parallel. A successful connection to either endpoint counts as online.
- An outage starts at the first failed check and ends at the first successful check. Durations are estimates at the ten-second sampling interval. When monitoring stops or the time between checks exceeds twenty seconds, that gap appears as unmonitored.
- History persists in `connectivity.sqlite3` next to `monitor.py`. The optional `--database` and `--port` arguments support independent runs. Use a separate database for each simultaneous run.
- The dashboard is served on `127.0.0.1` and refreshes automatically. Its time range controls apply to the timeline and summary. Outage rows show the full recorded duration, including any portion before the selected range.
