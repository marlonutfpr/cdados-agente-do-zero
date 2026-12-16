from mcp.server.mcpserver import MCPServer

from ferramentas import consultar_sql, listar_tabelas

mcp = MCPServer("vendas")
mcp.tool()(listar_tabelas)
mcp.tool()(consultar_sql)

if __name__ == "__main__":
    mcp.run()  # transporte stdio
