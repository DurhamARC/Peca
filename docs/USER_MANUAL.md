# User Manual

This guide walks through the main features of the Peca website and explains where to find important pieces of code. Use it as a starting point when exploring the project or when running the site locally.

## Website tour

### Landing page
- **URL**: `/`
- Presents a simple welcome message and a button that links to `/start/`.

### Chat interface
- **URL**: `/chat/<chat_id>/`
- Displays the conversation between the user and the bot.
- New messages are sent via a form POST. Each submission runs the agent pipeline and appends the bot reply to the page.

### Start chat
- **URL**: `/start/`
- Creates a new `Chat` object with a randomly selected active personality and redirects to the chat interface.

### Login & admin panel
- **URL**: `/login/` then `/admin-panel/`
- Admin users gain access to management pages for agents, personalities and the chat database as well as the debug chat view.

### Debug chat
- **URL**: `/debug-chat/`
- Allows admins to inspect every step produced by the agent pipeline. A drop-down lists active agents in their execution order. Messages and agent outputs are shown together with timestamps.

### Chat database
- **URL**: `/admin-panel/database/`
- Lists all chats stored in the database. Filters are available for personality and date range. The page links to a CSV export as well as detail views for each chat which include the recorded `AgentStep` objects.

## Code overview

Most of the logic lives inside the `core` Django app:

- **Models** (`core/models.py`)
  - `Personality` – initial prompts for new chats.
  - `Agent` – defines an ordered chain of processing steps.
  - `Chat`, `Message` and `AgentStep` – record conversations and pipeline activity.
- **Views** (`core/views.py`) – request handlers for the pages listed above.
- **Forms** (`core/forms.py`) – admin forms for agents and personalities.
- **Templates** (`core/templates/`) – HTML templates organised by feature.
- **Utilities** (`core/utils.py`) – helper classes and the agent pipeline implementation.

## Important processes

### Agent pipeline
The `run_pipeline` function in `core/utils.py` loads all active agents in their configured order. For each agent it:
1. Gathers recent conversation history using `_chat_history`.
2. Combines the history with the agent prompt and an optional personality prompt.
3. Sends the composed text to the selected LLM client.
4. Stores the resulting output as an `AgentStep`.
5. Feeds the output into the next agent until all agents have run.
The final output is stored as the chat summary and returned to the caller.

### Conversation history helper
`_chat_history(chat, limit=6)` collects the last few messages of a chat and returns them formatted as `"User: message"` or `"Bot: reply"` lines. This text becomes the input for the first agent in the pipeline.

### LLM clients
`get_llm_client(api_name)` provides a client object for the requested provider. If no specific implementation exists, an internal `_EchoClient` simply echoes the prompt which is useful for tests and development without API keys.

---

For a deeper dive into extending the project, see [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md).
