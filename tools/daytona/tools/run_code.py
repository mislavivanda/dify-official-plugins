import uuid
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from _client import build_client, get_sandbox

LANG_EXT = {"python": "py", "typescript": "ts", "javascript": "js"}
LANG_CMD = {"typescript": "npx -y tsx", "javascript": "node"}


class RunCodeTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
        daytona = build_client(self.runtime.credentials)

        sandbox_id = tool_parameters.get("sandbox_id", "")
        ephemeral = not sandbox_id
        language = tool_parameters.get("language", "python")
        if language not in LANG_EXT:
            raise ValueError(f"Invalid language: {language}. Must be python, typescript, or javascript.")

        if sandbox_id:
            sandbox = get_sandbox(daytona, sandbox_id)
        else:
            sandbox = daytona.create()

        try:
            code = tool_parameters["code"]

            if language == "python":
                response = sandbox.process.code_run(code)
            else:
                script_path = f"/tmp/dify_run_{uuid.uuid4().hex[:8]}.{LANG_EXT[language]}"
                sandbox.fs.upload_file(code.encode("utf-8"), script_path)
                try:
                    response = sandbox.process.exec(f"{LANG_CMD[language]} {script_path}")
                finally:
                    if not ephemeral:
                        try:
                            sandbox.fs.delete_file(script_path)
                        except Exception:
                            pass

            yield self.create_json_message({
                "exit_code": response.exit_code,
                "output": response.result,
                "sandbox_id": sandbox.id,
            })
        finally:
            if ephemeral:
                try:
                    sandbox.delete()
                except Exception:
                    pass
