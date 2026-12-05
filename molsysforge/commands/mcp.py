"""mcp command handler: serve molsysforge's commands as MCP tools over stdio."""


def execute(args):
    from molsysforge.mcp_server import serve
    return serve(args)
