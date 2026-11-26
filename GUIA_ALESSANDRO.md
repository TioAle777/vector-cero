# Guía rápida para Alessandro

## Respaldo gratuito cuando Gemini está saturado

Cuando **todos** los modelos de Gemini responden 429 (cuota agotada) o 503 (alta demanda), `gemini.py`
puede pedir la misma respuesta a otros proveedores **gratuitos**. Es opcional: si no configuras ninguna
clave, todo funciona exactamente igual que antes (la producción se reintenta más tarde).

| Clave en `.env` | Dónde se consigue (sin tarjeta) | Modelos que se usan |
|---|---|---|
| `OPENROUTER_API_KEY` | https://openrouter.ai/keys | Solo gratuitos, en este orden: `nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`, `google/gemma-4-31b-it:free`, `openrouter/free` |
| `GROQ_API_KEY` | https://console.groq.com/keys | `llama-3.3-70b-versatile` (plan gratuito) |

Pasos:

1. Crea la cuenta en el proveedor (basta con correo o Google) y genera una clave.
2. Pégala en tu `.env` local (`OPENROUTER_API_KEY=...` y/o `GROQ_API_KEY=...`). El `.env` nunca se sube a GitHub.
3. Para el robot de GitHub Actions: *Settings -> Secrets and variables -> Actions* y crea los secretos
   con el mismo nombre. Si no existen, el robot sigue solo con Gemini.

Cómo se comporta:

- Primero se prueba Gemini como siempre. El respaldo solo entra si Gemini está saturado.
- Se prueban los modelos de OpenRouter en orden y después Groq. Se usa el primero que responda.
- En el log verás `Gemini saturado: responde el respaldo gratuito proveedor:modelo`.
- Cuenta como una sola llamada dentro del tope `GEMINI_TOPE_VIDEO` (4 por video).
- Los planes gratuitos tienen límites diarios pequeños. Para un respaldo ocasional son suficientes.
- Los hechos se siguen verificando contra Wikipedia igual que con Gemini.
