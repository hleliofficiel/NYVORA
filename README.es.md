<p align="center">
  <img src="assets/banner.png" alt="NYVORA Agent" width="100%">
</p>

# NYVORA Agent ☤
<p align="center">
  <a href="README.md">NYVORA Agent</a> | <a href="README.md">NYVORA Desktop</a>
</p>
<p align="center">
  <a href="apps/docs/content/en/index.mdx"><img src="https://img.shields.io/badge/Docs-local-FFD700?style=for-the-badge" alt="Documentación"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Licencia-Apache--2.0-green?style=for-the-badge" alt="Licencia: Apache-2.0"></a>
  <a href="README.md"><img src="https://img.shields.io/badge/Lang-English-blue?style=for-the-badge" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/Lang-中文-red?style=for-the-badge" alt="中文"></a>
  <a href="README.ur-pk.md"><img src="https://img.shields.io/badge/Lang-اردو-green?style=for-the-badge" alt="اردو"></a>
</p>

**El agente de IA con mejora continua creado por NYVORA.** Es el único agente con un bucle de aprendizaje integrado: crea habilidades a partir de la experiencia, las mejora durante el uso, se impulsa a sí mismo a persistir el conocimiento, busca en sus propias conversaciones pasadas y construye un modelo cada vez más profundo de quién eres a lo largo de las sesiones. Ejecútalo en un VPS de $5, un clúster de GPUs o infraestructura sin servidor que cuesta casi nada cuando está inactivo. No está atado a tu laptop — habla con él desde Telegram mientras trabaja en una VM en la nube.

Usa cualquier modelo que quieras — [OpenRouter](https://openrouter.ai) (más de 200 modelos), [NovitaAI](https://novita.ai), [NVIDIA NIM](https://build.nvidia.com) (Nemotron), [Xiaomi MiMo](https://platform.xiaomimimo.com), [z.ai/GLM](https://z.ai), [Kimi/Moonshot](https://platform.moonshot.ai), [MiniMax](https://www.minimax.io), [Hugging Face](https://huggingface.co), OpenAI, o tu propio endpoint. Cambia con `nyvora model` — sin cambios de código, sin dependencias.

<table>
<tr><td><b>Una interfaz de terminal real</b></td><td>TUI completa con edición multilínea, autocompletado de comandos, historial de conversaciones, interrupción y redirección, y salida de herramientas en streaming.</td></tr>
<tr><td><b>Vive donde tú vives</b></td><td>Telegram, Discord, Slack, WhatsApp, Signal y CLI — todo desde un único proceso gateway. Transcripción de notas de voz, continuidad de conversación entre plataformas.</td></tr>
<tr><td><b>Un bucle de aprendizaje cerrado</b></td><td>Memoria curada por el agente con recordatorios periódicos. Creación autónoma de habilidades tras tareas complejas. Las habilidades mejoran solas durante el uso. Búsqueda FTS5 de sesiones con resumención por LLM para recuperación entre sesiones. Modelado de usuario dialéctico <a href="https://github.com/plastic-labs/honcho">Honcho</a>. Compatible con el estándar abierto de <a href="https://agentskills.io">agentskills.io</a>.</td></tr>
<tr><td><b>Automatizaciones programadas</b></td><td>Planificador cron integrado con entrega a cualquier plataforma. Informes diarios, copias de seguridad nocturnas, auditorías semanales — todo en lenguaje natural, ejecutándose de forma autónoma.</td></tr>
<tr><td><b>Delega y paraleliza</b></td><td>Lanza subagentes aislados para flujos de trabajo paralelos. Escribe scripts de Python que llaman a herramientas vía RPC, convirtiendo pipelines de múltiples pasos en turnos de coste cero de contexto.</td></tr>
<tr><td><b>Funciona en cualquier lugar, no solo en tu laptop</b></td><td>Seis backends de terminal — local, Docker, SSH, Singularity, Modal y Daytona. Daytona y Modal ofrecen persistencia sin servidor — el entorno de tu agente hiberna cuando está inactivo y se activa bajo demanda, costando casi nada entre sesiones. Ejecútalo en un VPS de $5 o un clúster de GPUs.</td></tr>
<tr><td><b>Listo para investigación</b></td><td>Generación de trayectorias en lote, compresión de trayectorias para entrenar la próxima generación de modelos de llamadas a herramientas.</td></tr>
</table>

---

## Instalación desde el código fuente

Desde una copia local del proyecto:

```bash
source ./activate
nyvora --help
```

En PowerShell, ejecuta `./activate.ps1` y luego `nyvora --help`.

## Primeros pasos

```bash
nyvora              # CLI interactiva — inicia una conversación
nyvora model        # Elige tu proveedor y modelo LLM
nyvora tools        # Configura qué herramientas están habilitadas
nyvora config set   # Establece valores de configuración individuales
nyvora gateway      # Inicia el gateway de mensajería (Telegram, Discord, etc.)
nyvora setup        # Ejecuta el asistente de configuración completo
nyvora claw migrate # Migra desde OpenClaw (si vienes de OpenClaw)
nyvora update       # Actualiza a la última versión
nyvora doctor       # Diagnostica cualquier problema
```

📖 **[Documentación completa →](apps/docs/content/en/index.mdx)**

---

## Proveedores de modelos

NYVORA admite proveedores de modelos y endpoints configurados por el usuario. Configura solo los servicios que elijas en los ajustes locales; los servicios de cuenta alojados no se activan de forma predeterminada.

---

## Referencia rápida: CLI vs Mensajería

NYVORA tiene dos puntos de entrada: inicia la interfaz de terminal con `nyvora`, o ejecuta el gateway y habla con él desde Telegram, Discord, Slack, WhatsApp, Signal o Email. Una vez en una conversación, muchos comandos de barra son compartidos entre ambas interfaces.

| Acción                              | CLI                                           | Plataformas de mensajería                                                         |
| ----------------------------------- | --------------------------------------------- | --------------------------------------------------------------------------------- |
| Empezar a chatear                   | `nyvora`                                      | Ejecuta `nyvora gateway setup` + `nyvora gateway start`, luego envía un mensaje al bot |
| Nueva conversación                  | `/new` o `/reset`                             | `/new` o `/reset`                                                                 |
| Cambiar modelo                      | `/model [proveedor:modelo]`                   | `/model [proveedor:modelo]`                                                       |
| Establecer personalidad             | `/personality [nombre]`                       | `/personality [nombre]`                                                           |
| Reintentar o deshacer último turno  | `/retry`, `/undo`                             | `/retry`, `/undo`                                                                 |
| Comprimir contexto / ver uso        | `/compress`, `/usage`, `/insights [--days N]` | `/compress`, `/usage`, `/insights [days]`                                         |
| Explorar habilidades                | `/skills` o `/<nombre-habilidad>`             | `/<nombre-habilidad>`                                                             |
| Interrumpir trabajo actual          | `Ctrl+C` o enviar un nuevo mensaje            | `/stop` o enviar un nuevo mensaje                                                 |
| Estado específico de plataforma     | `/platforms`                                  | `/status`, `/sethome`                                                             |

Para las listas de comandos completas, consulta la [guía de CLI](apps/docs/content/en/user-guide/cli.mdx) y la [guía del Gateway de Mensajería](apps/docs/content/en/user-guide/messaging/index.md).

---

## Documentación

Toda la documentación está en **[docs](apps/docs/content/en/index.mdx)**:

| Sección                                                                                             | Contenido                                                    |
| --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| [Inicio rápido](apps/docs/content/en/getting-started/quickstart.mdx)              | Instalar → configurar → primera conversación en 2 minutos   |
| [Uso de CLI](apps/docs/content/en/user-guide/cli.mdx)                             | Comandos, atajos de teclado, personalidades, sesiones        |
| [Configuración](apps/docs/content/en/user-guide/configuration.mdx)               | Archivo de configuración, proveedores, modelos, todas las opciones |
| [Gateway de Mensajería](apps/docs/content/en/user-guide/messaging/index.md)           | Telegram, Discord, Slack, WhatsApp, Signal, Home Assistant   |
| [Seguridad](apps/docs/content/en/user-guide/security.md)                        | Aprobación de comandos, emparejamiento por DM, aislamiento en contenedor |
| [Herramientas y Toolsets](apps/docs/content/en/user-guide/features/tools.md)   | Más de 40 herramientas, sistema de toolsets, backends de terminal |
| [Sistema de Habilidades](apps/docs/content/en/user-guide/features/skills.md)   | Memoria procedimental, Skills Hub, creación de habilidades   |
| [Memoria](apps/docs/content/en/user-guide/features/memory.md)                   | Memoria persistente, perfiles de usuario, mejores prácticas  |
| [Integración MCP](apps/docs/content/en/user-guide/features/mcp.md)              | Conecta cualquier servidor MCP para capacidades extendidas   |
| [Programación Cron](apps/docs/content/en/user-guide/features/cron.md)           | Tareas programadas con entrega a plataforma                  |
| [Archivos de Contexto](apps/docs/content/en/user-guide/features/context-files.md) | Contexto de proyecto que da forma a cada conversación      |
| [Arquitectura](apps/docs/content/en/developer-guide/architecture.md)            | Estructura del proyecto, bucle del agente, clases principales |
| [Contribuir](apps/docs/content/en/developer-guide/contributing.md)              | Configuración de desarrollo, proceso de PR, estilo de código |
| [Referencia de CLI](apps/docs/content/en/reference/cli-commands.md)             | Todos los comandos y flags                                   |
| [Variables de Entorno](apps/docs/content/en/reference/environment-variables.md) | Referencia completa de variables de entorno                  |

---

## Migración desde OpenClaw

Si vienes de OpenClaw, NYVORA puede importar automáticamente tu configuración, memorias, habilidades y claves API.

**Durante la configuración inicial:** El asistente de configuración (`nyvora setup`) detecta automáticamente `~/.openclaw` y ofrece migrar antes de que comience la configuración.

**En cualquier momento después de instalar:**

```bash
nyvora plugins install agent-importers  # una vez: OpenClaw, Claude Code, Codex y Cursor
nyvora claw migrate              # Migración interactiva (preset completo)
nyvora claw migrate --dry-run    # Vista previa de qué se migraría
nyvora claw migrate --preset user-data   # Migrar sin secretos
nyvora claw migrate --overwrite  # Sobreescribir conflictos existentes
```

Qué se importa:

- **SOUL.md** — archivo de personalidad
- **Memorias** — entradas de MEMORY.md y USER.md
- **Habilidades** — habilidades creadas por el usuario → `~/.nyvora/skills/openclaw-imports/`
- **Lista de comandos permitidos** — patrones de aprobación
- **Configuración de mensajería** — configuración de plataformas, usuarios permitidos, directorio de trabajo
- **Claves API** — secretos en lista de permitidos (Telegram, OpenRouter, OpenAI, Anthropic, ElevenLabs)
- **Assets de TTS** — archivos de audio del espacio de trabajo
- **Instrucciones del espacio de trabajo** — AGENTS.md (con `--workspace-target`)

Consulta `nyvora claw migrate --help` para todas las opciones, o usa la habilidad `openclaw-migration` para una migración guiada interactiva por el agente con vistas previas de dry-run.

---

## Contribuir

¡Las contribuciones son bienvenidas! Consulta la [Guía de Contribución](CONTRIBUTING.es.md) para la configuración del desarrollo, el estilo de código y el proceso de PR.

La configuración de PM, el entorno de pruebas con Python 3.14 y los comandos
de verificación están en [Development Setup](CONTRIBUTING.md#development-setup).

---

## Comunidad

- 📚 [Skills Hub](https://agentskills.io)
- 🔌 [computer-use-linux](https://github.com/avifenesh/computer-use-linux) — Servidor MCP de control de escritorio Linux para NYVORA y otros hosts MCP, con árboles de accesibilidad AT-SPI, entrada Wayland/X11, capturas de pantalla y targeting de ventanas del compositor.
- 🔌 [NyvoraClaw](https://github.com/AaronWong1999/nyvoraclaw) — Puente WeChat comunitario: Ejecuta NYVORA Agent y OpenClaw en la misma cuenta de WeChat.

---

## Licencia

El trabajo propio de NYVORA AGENT está bajo la Licencia Apache, Versión 2.0 — ver [LICENSE](LICENSE) y [NOTICE](NOTICE). Los componentes de terceros conservan sus propias licencias.
