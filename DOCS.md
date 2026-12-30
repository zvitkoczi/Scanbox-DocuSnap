# Irattár

Snap, categorize and track your mail with AI — plus utility meter readings,
straight into Home Assistant.

## Prerequisites

Before starting the add-on, set these up in Home Assistant:

1. **An AI Task entity** that supports image attachments (confirmed working
   with the Google Gemini integration's own AI Task entity, e.g.
   `ai_task.google_ai_task_2`). Settings → Devices & services → Add
   integration → search for your AI provider.
2. **A calendar for action items**, e.g. the *Local Calendar* integration,
   named `calendar.dokumentum_teendok` (or pick any name and set it below).

## Configuration

| Option | Description |
|---|---|
| `ai_task_entity_document` | AI Task entity used to analyze scanned documents (required). |
| `ai_task_entity_meter` | AI Task entity used to read utility meters (required; can be the same entity as above). |
| `calendar_entity` | Calendar entity that gets an event when a document needs action. Defaults to `calendar.dokumentum_teendok`. |
| `app_base_url` | Public base URL used to build the link back to a document from a calendar event description (e.g. your Cloudflare Tunnel domain). Leave empty if you don't need working links yet. |

## Usage

Open the add-on's web UI (via its Ingress panel in the Home Assistant
sidebar). Take a photo of a document or a meter; the result appears a few
seconds later, categorized and summarized, with a reminder on your calendar
if something needs action, or pushed straight into a sensor for meters.

## Known limitations

- Calendar sync is one-way: marking a document's action as done in the app
  does not remove the calendar event (Home Assistant has no
  `calendar.delete_event` action to do this with).
- Camera access inside the Ingress iframe on iOS Safari has not been tested
  yet.
