import os
import json
import asyncio
from typing import Any
from github import Github, GithubException, Auth
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

app = Server("github-mcp")

def get_github_client(token: str = None ) -> Github:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("GITHUB_TOKEN environment variable is not set.")
    return Github(auth=Auth.Token(token))

# Tool definitions

@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="create_repo",
            description="create a new Github repository",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "the name of the repository"},
                    "description": {"type": "string", "description": "a description of the repository (optional)"},
                    "private": {"type": "boolean", "description": "whether the repository should be private (optional, default: false)"}
                },
                "required": ["name"],
            },
        ),

        Tool(
            name="list_repos",
            description="list all Github repositories for the authenticated user",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "the maximum number of repositories to return (optional, default: 10)"}
                },

            },
        ),
        Tool(
            name="create_file",
            description="create a new file in a Github repository",
            inputSchema={
                "type": "object",
                "properties": {
                    "owner": {"type": "string", "description": "the owner of the repository (your Github username)"},
                    "repo": {"type": "string", "description": "the name of the repository (your Github repository name)"},
                    "path": {"type": "string", "description": "the path of the file to create (e.g. 'README.md')"},
                    "content": {"type": "string", "description": "the content of the file to create"},
                    "message": {"type": "string", "description": "the commit message for creating the file (optional, default: 'Create file')"}
                             
                },
                "required": ["owner", "repo", "path", "content", "message"],
            },
        )
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    try:
        g = get_github_client()

        if name == "create_repo":
            user = g.get_user()
            repo = user.create_repo(
                name=arguments["name"],
                description=arguments.get("description", ""),
                private=arguments.get("private", False),
                auto_init=True,
            )
            result = {
                "status": "success",
                "message": f"Repository '{repo.name}' created successfully.",
                "url": repo.html_url,
                "clone_url": repo.clone_url,
            }
        
        elif name == "list_repos":
            user = g.get_user()
            limit = arguments.get("limit", 20)
            repos = [
                {
                    "name": r.full_name,
                    "private": r.private,
                    "stars": r.stargazers_count,
                    "url": r.html_url,
                }
                for r in user.get_repos()[:limit]
            ]
            result = {"total": len(repos), "repos": repos}

        elif name == "create_file":
            repo = g.get_repo(f"{arguments['owner']}/{arguments['repo']}")
            res = repo.create_file(
                path=arguments["path"],
                message=arguments["message"],
                content=arguments["content"],
            )
            result = {
                "status": "success",
                "message": f"File '{arguments['path']}' created successfully in repository '{arguments['repo']}'.",
                "commit_sha": res["commit"].sha,
                "url": res["content"].html_url,
            }

        else:
            result = {"error": f"Unknown tool: {name}"}

    except GithubException as e:
        result = {"error": f"Github API error: {e.data.get('message', str(e))}"}
    except Exception as e:
        result = {"error": f"An error occurred: {str(e)}"}

    return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())