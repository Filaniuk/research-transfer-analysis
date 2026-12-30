# API guide

The API runs on: `http://127.0.0.1:8000` by default.
No authentication or custom headers are needed.

## Endpoints

| Method | Path | Does |
|---|---|---|
| `GET` | `/docs` | Swagger UI to try every request |
| `POST` | `/contexts` | Upload a project documents (context) and processes it (including visuals). Gives back `{id}`.|
| `GET` | `/contexts` | List uploads |
| `GET` | `/contexts/{id}` | Show an upload and its processing status |
| `POST` | `/contexts/{id}/report` | Build the report |
| `GET` | `/contexts/{id}/report/status` | Show the report's progress and build times |
| `GET` | `/contexts/{id}/report` | Download the PDF |
| `GET` | `/reports` | List reports, each with its total build time |

## Inputs for `POST` `/contexts`

Upload project documents (context).

| Endpoint | In | Name | Required | Value |
|---|---|---|---|---|
| `POST /contexts` | header | `Content-Type` | yes | `multipart/form-data` |
| `POST /contexts` | body | `title` | yes (only one) | Project name |
| `POST /contexts` | body | `project_url` | yes (only one) | The project's web page |
| `POST /contexts` | body | `files` | no (many) | PDF, Word, PowerPoint, Excel, images, EPUB, XPS, text, Markdown, CSV, JSON, HTML, XML |
| `POST /contexts` | body | `context_urls` | no (many) | Up to 10 more web pages |

Send at least one file or context URL.


## Inputs for `POST` `/contexts/{id}/report`

Create a report based on the processed context.

| Endpoint | In | Name | Required | Value |
|---|---|---|---|---|
| `POST /contexts/{id}/report` | query | `fresh` | no (default) | `true` builds report from scratch using the same context |
| `POST /contexts/{id}/report` | query | `rerun_last_phase` | no | `true` builds the last finished section again, then any missing ones; default `false` |

Without either, a report continues after its last finished section.

## Example

Replace `{id}` with the `id` from the upload response (first curl).

```bash
curl -F title=MyProject -F project_url=https://example.org/project -F files=@proposal.pdf http://127.0.0.1:8000/contexts
curl http://127.0.0.1:8000/contexts/{id}
curl -X POST "http://127.0.0.1:8000/contexts/{id}/report?fresh=false"
curl http://127.0.0.1:8000/contexts/{id}/report/status
curl -o report.pdf http://127.0.0.1:8000/contexts/{id}/report
```

## Status

Context and report each have a status: `processing`, `done` or `failed`. And an exact execution error (if occurs).

Build times are in seconds: `seconds` per phase (report status only) and `total_seconds`, the sum of all phases. They are
`null` until the phase or the whole report is built, and for reports built before times were saved.

| Code | Meaning |
|---|---|
| `202` | Accepted, runs in the background |
| `404` | Unknown `id` |
| `409` | Another one is still processing, or the step before is not done |
| `422` | A field is missing or invalid |
