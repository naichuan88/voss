# VOSS Configuration

VOSS loads configuration without requiring any file. When a file is present, the
merge order is:

1. built-in defaults
2. project config: `D:\agent\voss\voss.yaml`
3. user config: `%APPDATA%\voss\config.yaml` on Windows, `~/.config/voss/config.yaml` elsewhere
4. `VOSS_CONFIG`
5. environment variables
6. explicit CLI/config path arguments

## DeepSeek Example

The project-level model configuration is stored in `D:\agent\voss\voss.yaml`.
Do not put API keys in this file.

```yaml
version: 1
llm:
  provider: deepseek
  model: deepseek-v4-pro
  base_url: https://api.deepseek.com
  temperature: 0.2
  timeout_seconds: 60
tools:
  confirm_policy: auto
  allowed_roots: []
  whitelist:
  - web_search
  - web_fetch
search:
  provider: serpapi
  engine: google
  hl: zh-cn
  gl: cn
  num: 10
  timeout_seconds: 10
  cache_ttl_seconds: 300
```

Set the API key as an environment variable:

```powershell
$env:VOSS_LLM_API_KEY="<your DeepSeek API key>"
$env:VOSS_SEARCH_API_KEY="<your SerpAPI key>"
```

Persist it for future Windows terminals:

```powershell
[Environment]::SetEnvironmentVariable("VOSS_LLM_API_KEY", "<your DeepSeek API key>", "User")
[Environment]::SetEnvironmentVariable("VOSS_SEARCH_API_KEY", "<your SerpAPI key>", "User")
```

## Validate Configuration

Show the effective merged configuration. Sensitive fields are masked.

```powershell
voss config show
```

Run a one-shot hader command. It will still enforce authorization before any
model call.

```powershell
voss hader --once --request "test"
```

Run a direct model smoke test from Python:

```powershell
@'
from voss.core.llm.react_adapter import VossReActAdapter

print(VossReActAdapter().generate("Reply with OK."))
'@ | python -
```
