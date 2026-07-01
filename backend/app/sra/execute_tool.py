"""
execute_tool.py
===============
This module is kept for backward-compatibility imports only.

All database execution logic now lives inside the individual tool functions
in app/sra/tools/marks_service.py. The LangGraph ToolNode calls those tools
directly when the LLM emits a tool_call.

Nothing in this file is part of the active pipeline.
"""
