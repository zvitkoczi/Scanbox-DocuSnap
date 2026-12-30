# Scanbox DocuSnap

Photograph mail, bills and utility meters on your phone. Review the AI-generated category, summary, action items and readings before saving them, then sync dated actions and meter readings to Home Assistant.

## Setup

Requires Node.js 20 or newer, an OpenAI API key with access to a vision-capable model, and a Home Assistant long-lived access token. Start with environment variables:

```sh
export OPENAI_API_KEY="your-openai-key"
export HA_URL="http://homeassistant.local:8123"
export HA_TOKEN="your-home-assistant-token"
export HA_CALENDAR="calendar.your_calendar"
npm start
```

Open `http://127.0.0.1:3000`. To use a phone, set `HOST=0.0.0.0` and access the server at its LAN address and port 3000 (`PORT` can change the port). **There is no built-in authentication or encryption.** Only expose it on a trusted network, or put it behind an authenticated HTTPS reverse proxy; never expose it directly to the internet. Use HTTPS for Home Assistant when traffic leaves a trusted network.

`OPENAI_MODEL` optionally selects another vision-capable OpenAI model (default `gpt-4o-mini`). `HA_CALENDAR` must be a writable Home Assistant calendar entity; it is only required for dated actions. Restart the app after changing settings.

## Use

Choose mail or meter, take or select a JPEG, PNG or WebP photo (up to 10 MB), and analyze it. The photo is sent to OpenAI for processing but is not saved by this app. Correct the results, then save. For actions enter one per line as `YYYY-MM-DD | description`, or leave the date blank if unknown. Click **Sync to Home Assistant** on a saved record. Dated actions become all-day calendar events; undated actions remain visible in Scanbox. Meter readings update `sensor.scanbox_electricity`, `sensor.scanbox_gas`, `sensor.scanbox_water`, `sensor.scanbox_heat`, or `sensor.scanbox_other`.

Sync failures are displayed and can be retried. Successfully synced actions are tracked locally to avoid recreating them on a normal retry. If Home Assistant accepts an event but the connection fails before the response reaches Scanbox, check the calendar before retrying to avoid a duplicate. Meter sensors are set through Home Assistant's state API and are temporary: Home Assistant can lose them after a restart. To restore a reading, create and sync a new record. A newer synced reading cannot be overwritten by syncing an older saved record.

Records are stored in `data/records.json` on the server and are not encrypted; back up this file if needed. Access to the app provides access to all saved records. AI extraction can be wrong: always verify dates, action items and readings before saving or syncing.

## Tests

Run `npm test`.
