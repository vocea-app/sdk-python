# vocea-sdk

SDK oficial de Vocea para Python 3.10+. Una sola clave de API de organización da acceso a la
**cuenta** (saldo y pagos), **Speech** (voz a partir de texto, clonado, transcripción) y **Calls**
(llamadas de voz automáticas), sobre un solo host de entrada.

```bash
pip install vocea-sdk        # única dependencia: httpx
```

```python
from vocea_sdk import VoceaClient

with VoceaClient() as vocea:                      # lee VOCEA_API_KEY
    print(vocea.account.wallet.get().available_usd)
```

```python
audio = vocea.speech.audios.generate(
    provider_voice_id="…", text="Hola, mundo", language_code="es"
)
vocea.speech.audios.download_to(audio.id, "hola.mp3")
```

## Configuración

| Opción | Por omisión | Qué hace |
|---|---|---|
| `api_key` | `VOCEA_API_KEY` | Clave de organización `vca_…` (se crea en la web de la cuenta, Organización → Claves de API). Sin ella o sin el prefijo `vca_`, `VoceaConfigError` al construir. |
| `account_url` | `VOCEA_ACCOUNT_URL` o `https://account.vocea.app` | Único host escrito en el SDK. Debe ser `https://` (`http://` solo para `localhost`, `127.0.0.1`, `[::1]`). |
| `timeout` | `120.0` | Segundos por petición (cada fase: conexión, envío, lectura). Sobrescribible por llamada con `timeout=`. |
| `max_retries` | `2` | Reintentos (hasta `1 + max_retries` intentos). `0` los desactiva. |
| `app_info` | — | Texto que se añade al `User-Agent`. |
| `http_client` | — | Un `httpx.Client` propio (proxies, pruebas con `httpx.MockTransport`). No se cierra con `close()`. |

La clave se envía siempre como `Authorization: Bearer …` y nunca aparece en `repr`, errores ni
registros (se muestra como `vca_xxxxxxxx…`). Construir el cliente no hace red.

### Descubrimiento

Los hosts de Speech y Calls no están escritos en el SDK: salen de
`GET {account_url}/.well-known/vocea.json`, que se pide en la primera llamada, se guarda en memoria
(`Cache-Control`, entre 30 s y 1 h, con `ETag`), se pide una sola vez aunque haya muchas llamadas
concurrentes y, si la cuenta no responde, se sigue usando la última copia hasta 24 h. Si el
documento no lista un producto, la llamada lanza `VoceaProductUnavailableError`.

```python
vocea.discovery()           # DiscoveryDocument vigente
vocea.refresh_discovery()   # lo pide ya, saltando la caché
vocea.products()            # productos publicados
```

### Cualquier producto: `request`

```python
vocea.request("calls", "GET", "/workspaces")                       # JSON decodificado
vocea.request("speech", "POST", "/algo-nuevo", json={"a": 1}, idempotency_key="k")
```

Todos los métodos de abajo se implementan sobre esta misma función: autenticación, reintentos y
errores son los mismos.

## Superficie

Los parámetros son kwargs en `snake_case`; las respuestas son `@dataclass` con los campos en
`snake_case` (`audio.text_content`) y el JSON original en `.raw`. Los campos que el SDK no
conoce se ignoran sin error; los que no llegan quedan en `None`. Los importes se devuelven como
los manda la API (cadenas decimales en cuenta y Calls, números en Speech) y los instantes como
cadenas RFC 3339.

### `vocea.account` (las 6 rutas que aceptan clave)

| Método | Ámbito |
|---|---|
| `me()` | cualquiera |
| `organization_id()` | cualquiera |
| `wallet.get()` · `wallet.list_transactions(...)` · `wallet.list_transactions_all(...)` · `wallet.list_holds(status=)` · `wallet.list_workspaces()` | `account:wallet.read` |
| `billing.list_packages()` | pública |
| `billing.create_checkout(package_id, success_url=)` | `account:billing.write` y que quien creó la clave sea `owner` |

`organization_id` es opcional en todos (por omisión, la de la clave).

### `vocea.speech`

| Recurso | Métodos | Ámbito |
|---|---|---|
| `audios` | `generate` · `list` · `list_all` · `get` · `download` · `download_to` · `delete` | `speech:generate` (generate, delete); `speech:read` (el resto) |
| `stt` | `transcribe` · `list_transcriptions` · `list_transcriptions_all` · `delete_transcription` | `speech:transcribe`; `speech:read` (listar) |
| `voices` | `list` · `list_all` · `list_public` · `list_public_all` · `explore` · `explore_all` · `get` · `sample` · `sample_to` · `clone` · `update` · `update_metadata` · `update_providers` · `toggle_favorite` · `delete` | `speech:read`; `speech:voices.write` (clone, update*, toggle_favorite, delete) |
| `models` | `list` · `get` · `languages` · `lite_languages` · `config` | `speech:read` en `list` (precio de la organización); el resto, público |
| `providers` | `list` | `speech:read` |
| `countries` | `list` · `regions` | `speech:read` |

```python
from vocea_sdk import premium_params, standard_params, studio_params

audio = vocea.speech.audios.generate(
    text="Hola", language_code="es",
    provider_voice_id="…",                      # id de speech.voices.explore() con source == "provider"
    speed=1.1, advanced_params=standard_params(expressiveness=60),
)
```

`generate` exige exactamente uno de `voice_id` y `provider_voice_id` (`ValueError` sin red) y no se
reintenta tras enviar: Speech no admite `Idempotency-Key` y repetirlo podría cobrar dos veces.
`audio.audio_url` es la URL pública de reproducción.

Hay cuatro calidades, para voces del catálogo y clonadas: Standard (`inworld`), Premium (`minimax`),
Studio (`elevenlabs`) y Expressive (`fishaudio`). La decide el `tts_model_id`;
`vocea.speech.providers.list()` devuelve las disponibles. Standard, Premium y Studio tienen sus
parámetros avanzados (`standard_params`, `premium_params`, `studio_params`). Expressive no tiene: la
emoción se escribe en el texto, entre corchetes, por ejemplo `[emocionado]` o `[susurrando]`.

```python
audio = vocea.speech.audios.generate(
    text="[emocionado] ¡Llegó tu pedido! [susurrando] Es una sorpresa.", language_code="es",
    provider_voice_id="…",                      # voz con provider_name == "fishaudio"
    tts_model_id="…",                           # modelo de Expressive, de speech.models.list()
)
```

Subidas (`transcribe`, `clone`): bytes, un binario abierto, una ruta (`str` o `PathLike`, se lee
entera) o una tupla `(nombre, datos[, tipo])`; `clone` acepta de 1 a 20 muestras.

```python
vocea.speech.stt.transcribe("grabacion.mp3", language="es-ES")
vocea.speech.voices.clone(name="Mi voz", audio_sample=["a.mp3", "b.mp3"], provider_ids=["…"])
```

Descargas: `download(...) -> bytes`, `download_to(..., destino) -> int` (ruta o binario, en streaming);
`voices.sample` y `voices.sample_to` igual.

### `vocea.calls`

Casi todo cuelga de un espacio de trabajo: el primer argumento es `workspace_id`. Los ámbitos no se
implican entre sí (`calls:write` no da `calls:read`; el contenido completo de una llamada pide
`calls:read` + `calls:transcripts.read`). Con una clave se actúa como operador y las respuestas
pasan por una lista blanca de campos.

| Recurso | Métodos | Ámbito |
|---|---|---|
| `data_declaration()` | | cualquier `calls:*` |
| `templates`, `countries` | `list` | `calls:read` |
| `workspaces` | `list` · `get` | `calls:read` |
| `agents` | `list` · `get` · `create` · `replace` · `delete` | `calls:read`; `calls:write` (create, replace, delete) |
| `voices` | `list` | `calls:read` |
| `metrics` | `get(ws, from_=, to=, tz=)` | `calls:read` |
| `caller_ids`, `schedule` | `get` | `calls:read` |
| `calls` | `list` · `list_all` · `get` · `create` · `cancel` | `calls:read` (+`calls:transcripts.read` para el contenido); `calls:write` (create, cancel) |
| `campaigns` | `list` · `list_all` · `get` · `create` · `update` · `delete` · `start` · `pause` · `resume` · `cancel` · `progress` | `calls:read` (list, get, progress); `calls:write` el resto |
| `orders` | `create` · `list` · `list_all` · `get` | `calls:write` (create); `calls:read` |
| `imports` | `create` · `list` · `get` | `calls:write` (create); `calls:read` |
| `callbacks` | `list` · `list_all` · `get` · `create` · `reschedule` · `cancel` · `pending_by_schedule` | `calls:read`; `calls:write` (create, reschedule, cancel) |
| `notes` | `list` · `list_all` · `get` | `calls:transcripts.read` |

Cosas que conviene saber:

- **`calls.calls.create` llama a una persona de verdad y gasta saldo** (límite 5/min por persona que
  creó la clave). `authorized` es obligatorio y el SDK **no** lo pone por ti: es la confirmación de que
  la persona autorizó la llamada. `campaigns.start` y `campaigns.resume` también gastan saldo.
- **Declaración de datos**: `orders.create` e `imports.create` exigen `data_declaration`
  (`{"accepted": True, "version": vocea.calls.data_declaration().version}`). El SDK nunca la acepta
  por nadie.
- **Idempotencia**: `calls.create` y `orders.create` envían una `Idempotency-Key` (la tuya o un UUID
  v4 generado), igual en todos los reintentos; el resultado trae `idempotency_key` y `replayed`.
- **Parámetros opcionales**: lo que no pasas no se envía (Calls rechaza campos desconocidos).
  `None` se envía como `null` cuando significa algo (`backup_voice_id=None` borra la voz de respaldo;
  `campaigns.update(schedule=None)` hereda el horario del espacio; `from_number_id=None` es
  «automático»). `UNSET` es el valor «no enviar» explícito.
- **Grabaciones**: solo se escuchan desde la web; una clave de API no da acceso a ellas.
- `notes.list` y el campo `note` de las rellamadas piden `calls:transcripts.read`.
- No existen con clave (y el SDK no los ofrece): crear espacios, gasto y tope, agenda humana, equipo,
  números propios, lista de «no llamar», gestión de webhooks, informes CSV, exportación de pedidos.

## Errores

```
VoceaError
├── VoceaConfigError                 opciones inválidas (sin red)
├── VoceaDiscoveryError              documento ilegible, versión no soportada, cuenta inalcanzable
├── VoceaProductUnavailableError     .product: el código no está en el descubrimiento
├── VoceaConnectionError             red; la causa va en __cause__
│   └── VoceaTimeoutError
├── VoceaWebhookVerificationError
└── VoceaAPIError                    respuesta HTTP no 2xx
    ├── BadRequestError (400, 413, 415, 422) · AuthenticationError (401) · PaymentRequiredError (402)
    ├── PermissionDeniedError (403)
    │   ├── InsufficientScopeError   .required_scope
    │   ├── ApiKeyNotAllowedError
    │   └── ProductNotEntitledError
    ├── NotFoundError (404) · ConflictError (409) · RateLimitError (429, .retry_after)
    └── ServerError (5xx)
        └── ServiceUnavailableError (503)
```

`VoceaAPIError` trae `status`, `code` (normalizado, en minúsculas), `raw_code` (tal cual vino),
`message`, `field`, `details`, `product`, `request_id`, `retry_after` y `body`. La cuenta y Calls
responden `{"error": {"code", "message", …}}`; Speech, `{"statusCode", "errorCode", "details"}`
(a menudo solo `statusCode`: entonces `code` sale del estado, p. ej. `unauthenticated`).

```python
from vocea_sdk import InsufficientScopeError, PaymentRequiredError

try:
    vocea.speech.audios.generate(...)
except PaymentRequiredError as e:       # e.code == "insufficient_balance" | "spend_limit_reached"
    ...
except InsufficientScopeError as e:
    print("a la clave le falta", e.required_scope)
```

Los argumentos inválidos detectados sin red (p. ej. `voice_id` y `provider_voice_id` a la vez) son
`ValueError`, no `VoceaError`.

Casos que conviene distinguir:

| Caso | Cuenta | Speech | Calls |
|---|---|---|---|
| Clave inválida, revocada, caducada, o su creador dejó de ser owner/admin | `401 unauthenticated` | `401` | `401 unauthenticated` |
| Muchas claves inválidas desde la misma IP | `429 rate_limited` en vez de 401 | — | — |
| La ruta no admite clave | `403 api_key_not_allowed` | `403` `API_KEY_NOT_ALLOWED` | `403 api_key_not_allowed` |
| Falta el ámbito | `403 insufficient_scope` + `details.scope` | `403` `INSUFFICIENT_SCOPE` | `403 insufficient_scope` |
| Organización sin el producto | — | `403` `PRODUCT_NOT_ENTITLED` | `403 product_not_entitled` |
| Sin saldo / límite | — | `402` `INSUFFICIENT_BALANCE` / `SPEND_LIMIT_REACHED` | `402 insufficient_balance` / `spend_limit_reached` / `workspace_limit_reached` |
| La cuenta no responde al producto | — | `503` `AUTH_UNAVAILABLE`, `WALLET_UNAVAILABLE` | `503 platform_unavailable` |
| Cobro sin confirmar | — | `503` `SETTLEMENT_PENDING` (no repetir; se resuelve solo) | — |

## Reintentos

Hasta `1 + max_retries` intentos, con espera `min(8 s, 0,5 s × 2ⁿ) × aleatorio[0,5; 1)` o el
`Retry-After` de la respuesta (si es mayor de 60 s no se reintenta). Se reintenta:

- fallos **antes de enviar** (DNS, conexión rechazada): cualquier método; antes se refresca el
  descubrimiento, así que un host movido no rompe nada;
- timeouts y cortes **tras enviar**, y `502`/`503`/`504`: solo `GET`, `HEAD`, `PUT` y `POST` con
  `Idempotency-Key` (nunca `503 SETTLEMENT_PENDING`);
- `429` **con** `Retry-After`: cualquier método; `409 idempotency_in_progress` en `POST` con clave.

`DELETE` y `PATCH` no se reintentan tras enviar, ni `500` ni los demás `4xx`.

## Paginación

Cada API pagina a su manera y el SDK no lo disfraza: `list(...)` devuelve la página tal como llega y
`list_all(...)` es un iterador perezoso que recorre todas (usa el límite máximo de la ruta salvo que
pases `limit=`/`page_size=`).

```python
for audio in vocea.speech.audios.list_all():
    ...
```

## Webhooks de Calls

Se configuran en la web; el SDK solo **verifica** (sin red y sin cliente). Pasa el cuerpo **crudo**,
no el JSON reserializado:

```python
from vocea_sdk import VoceaWebhookVerificationError, webhooks

@app.post("/vocea")                                   # Flask
def vocea_webhook():
    try:
        event = webhooks.verify(request.get_data(), request.headers, SECRET)
    except VoceaWebhookVerificationError:
        return "", 400
    print(event.type, event.workspace_id, event.data)  # call.ended, order.updated…
    return "", 204
```

Tolerancia de 300 s (`tolerance_seconds=`), comparación en tiempo constante y aceptación de dos
firmas durante una rotación de secreto. Deduplica por `event.id` y responde `2xx` en menos de 10 s:
el SDK no lo hace por ti.

## Desarrollo

```bash
python -m pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest          # unitarias, sin red
pytest e2e -m e2e                                                  # contra la API real, solo a demanda
```

La suite e2e necesita `VOCEA_API_KEY` (clave con los 9 ámbitos de una organización de
prueba); opcionales `VOCEA_ACCOUNT_URL`, `VOCEA_E2E_LIMITED_KEY`,
`VOCEA_E2E_WORKSPACE_ID`, `VOCEA_E2E_SPEND=1`, `VOCEA_E2E_CALL_TO` y `VOCEA_E2E_CHECKOUT=1`. Se lee
de un `.env` local ignorado por git; sin `VOCEA_API_KEY` se salta entera y nunca corre en CI.

## Cambios

### 1.2.0

- Calidad **Expressive** (proveedor `fishaudio`) para voces del catálogo, clonadas y generación de
  audio. La emoción se escribe en el texto, entre corchetes; no tiene parámetros avanzados.

### 1.1.0

- **Se retira `calls.calls.get_recording`**, con su tipo de respuesta y la constante de ámbito `Scopes.CALLS_RECORDINGS_READ`. Las grabaciones de llamadas
  solo se escuchan desde la web: las claves de API ya no dan acceso a ellas.
- Con una versión 1.0.0, esa llamada responde ahora `403` (`api_key_not_allowed`).
- Las claves que tenían ese permiso siguen funcionando con los demás.
- Los datos sobre la grabación que devuelven las llamadas y los espacios de trabajo, y el aviso
  `call.recording_ready`, no cambian.

## Migración de 0.x a 1.0

**Qué cambia y por qué.** Desde la cuenta global de Vocea, la identidad, el saldo y los pagos son de la
**organización**, y las claves son **de organización con ámbitos**. Las claves personales de 0.x **ya
no funcionan**. Crea una clave nueva en la web de la cuenta (Organización → Claves de API) con los
ámbitos que necesites.

| 0.x | 1.0 |
|---|---|
| `VoceaClient(api_key, base_url)` | `VoceaClient(api_key=…, account_url=…)`. `base_url` desaparece: los hosts salen del descubrimiento. |
| `auth.*` (register, login, verify, forgot, reset, logout) | No existe: se hace en la web de la cuenta. |
| `users.me()` | `account.me()` |
| `users.update`, `users.delete_account`, `users.api_key_status/create_api_key/delete_api_key` | No existen con clave (web de la cuenta). |
| `users.balance()` | `account.wallet.get()` (`available_usd`, cadena) |
| `balance.list_packages()` | `account.billing.list_packages()` |
| `balance.checkout(package_id, success_url)` | `account.billing.create_checkout(package_id, success_url=…)` (necesita `account:billing.write` y que quien creó la clave sea owner) |
| `balance.list_transactions(...)` | `account.wallet.list_transactions(...)` (`page_size`, tipos nuevos, importes en cadena) |
| `balance.referrals`, `balance.referral_history` | No existen con clave (panel de afiliado en la web). |
| `client.audios.*`, `client.stt.*`, `client.voices.*`, `client.models.*` | `client.speech.audios.*`, `client.speech.stt.*`, `client.speech.voices.*`, `client.speech.models.*` |
| `audios.generate(voice_id, text, language_code)` | `speech.audios.generate(text=…, language_code=…, voice_id=…)` (solo kwargs; `speed` ya no se envía si no se pasa) |
| `audios.play_url(id)` | `audio.audio_url` de la respuesta |
| `voices.favorite(id)` | `speech.voices.toggle_favorite(id)` (devuelve `SpeechFavoriteResult`) |
| `voices.clone(name, audio_samples=[(nombre, binario, tipo)], …)` | `speech.voices.clone(name=…, audio_sample=[…], provider_ids=[…])` (admite rutas, bytes y tuplas) |
| `stt.transcribe(file, filename, language)` | `speech.stt.transcribe(audio, language=…)` |
| `voices.earnings(id)`, `voices.request_public(id)` | Ya no existen en la API. |
| — | `speech.providers.list()`, `speech.countries.*`, `speech.voices.explore()`, `speech.voices.update_providers()` (nuevos) |
| — | `calls.*` (nuevo) y `webhooks.verify` |
| `VoceaError(status_code, body)` con `error_code` | `VoceaAPIError` y subclases con `status`, `code` (minúsculas, normalizado), `raw_code`, `details`, `request_id`. `VoceaError` es ahora la base de todo. |
| Modelos con atributos camelCase (`model.textContent`) | snake_case (`model.text_content`); el JSON original en `model.raw` |
| Sin reintentos ni `with`; un cliente HTTP por petición | reintentos (arriba), `with VoceaClient() as c:` y un `httpx.Client` por cliente |

## Licencia

MIT
