# GNS3 AI Agent Integration

This document describes the AI agent integration that enables natural language network design in GNS3.

## Overview

The AI agent allows users to describe networks in natural language, and the agent automatically:
- Creates network topologies (routers, switches, hosts)
- Connects devices with links
- Configures devices with appropriate settings
- Troubleshoots connectivity issues

This is similar to how Cursor enhanced VS Code with AI capabilities for coding.

## Architecture

```
User Natural Language Input
         ↓
    Chat Interface
         ↓
    AI Agent (ReAct Loop)
         ↓
    Tool Executor
         ↓
    GNS3 API / Topology
```

### Components

1. **Chat Dock Widget** (`gns3/chat_dock_widget.py`)
   - User interface for interacting with the AI
   - Displays conversation history and AI responses
   - Send button and text input

2. **LLM Client** (`gns3/ai/llm_client.py`)
   - Supports both OpenAI (GPT-4) and Anthropic (Claude) APIs
   - Auto-detects provider from API key format
   - Handles streaming responses
   - Manages conversation history

3. **Tool Definitions** (`gns3/ai/tools/`)
   - Topology tools: create_node, create_link, start_node, etc.
   - Console tools: configure_device, run_show_command
   - Diagnostic tools: ping_test, verify_ospf_neighbors

4. **Tool Executor** (`gns3/ai/executor.py`)
   - Executes tool calls by wrapping GNS3 functionality
   - Calls TemplateManager, Topology, Controller classes

5. **Context Engine** (`gns3/ai/context.py`)
   - Injects current topology state into AI prompts
   - Lists available device templates
   - Provides project information

6. **System Prompt** (`gns3/ai/prompts/system.py`)
   - Contains networking knowledge (Cisco IOS, OSPF, BGP, VLANs)
   - Best practices and configuration templates
   - Guides the AI on how to build networks

7. **Network Agent** (`gns3/ai/agent.py`)
   - Main ReAct loop: Reason → Act → Observe → Repeat
   - Coordinates between LLM, tools, and UI
   - Qt signals for UI integration

## Setup

### Prerequisites

1. **Python 3.10+** with PyQt6
2. **API Key** - Choose one:
   - **OpenAI** - Get from [https://platform.openai.com/api-keys](https://platform.openai.com/api-keys)
   - **Anthropic** - Get from [https://console.anthropic.com/](https://console.anthropic.com/)
3. **GNS3 Server** running (local or remote)

### Installation

1. Install dependencies:
```bash
cd gns3-gui
pip install -r requirements.txt
```

New dependencies added:
- `httpx>=0.25.0` - Async HTTP client
- `qasync>=0.24.0` - Qt async event loop

2. Set your API key (choose one):

**For OpenAI (GPT-4):**
```bash
export OPENAI_API_KEY='sk-...'
```

**For Anthropic (Claude):**
```bash
export ANTHROPIC_API_KEY='sk-ant-...'
```

Add to your shell profile for persistence:
```bash
# For OpenAI
echo 'export OPENAI_API_KEY="sk-..."' >> ~/.bashrc

# OR for Anthropic
echo 'export ANTHROPIC_API_KEY="sk-ant-..."' >> ~/.bashrc

source ~/.bashrc
```

3. Run GNS3:
```bash
python3 -m gns3
```

**Note:** The system will auto-detect which provider to use based on which environment variable is set. If both are set, OpenAI is preferred.

## Usage

### Opening the AI Chat

1. Launch GNS3
2. Open or create a project
3. View menu → AI Chat (or dock widget will be visible by default)

### Example Interactions

**Basic Topology:**
```
You: Create two routers R1 and R2 connected together
AI: [Creates R1 and R2, connects them via GigabitEthernet0/0]
```

**OSPF Lab:**
```
You: Build a triangle OSPF topology with 3 routers
AI: [Creates R1, R2, R3 in triangle, configures OSPF area 0]
```

**Enterprise Network:**
```
You: Create a small enterprise network with:
- 1 core router
- 2 distribution switches  
- 4 VLANs (Sales, Engineering, HR, Guest)
AI: [Builds multi-tier topology with proper VLAN configuration]
```

**Troubleshooting:**
```
You: Why can't PC1 ping PC2?
AI: [Checks topology, interface status, routing tables, diagnoses issue]
```

## Available Commands

The AI understands natural language, but here are command patterns:

### Topology Management
- "Create a router named R1"
- "Add a switch called SW1"
- "Connect R1 port Gi0/0 to R2 port Gi0/0"
- "Start all devices"
- "Show me the current topology"

### Configuration
- "Configure OSPF on all routers"
- "Set up VLAN 10 for Sales department"
- "Configure BGP peering between R1 and R2"
- "Add a default route on R1 pointing to 10.0.0.1"

### Verification
- "Show R1's routing table"
- "Check if OSPF neighbors are up"
- "Verify connectivity between PC1 and PC2"
- "Display interface status on SW1"

## Current Limitations

### Console Commands (Not Yet Implemented)
The following features require WebSocket console connections (work in progress):
- `configure_device` - Sending actual CLI commands to devices
- `run_show_command` - Capturing command output
- `ping_test` - Running ping from devices
- Device configuration verification

These tools return stub responses indicating the console manager needs implementation.

### Workarounds
Currently, the AI agent can:
✅ Create network topologies
✅ Create and connect devices
✅ Start/stop nodes
✅ Read current topology state
✅ List available templates

For device configuration:
- Manually use GNS3's console for now
- Or implement the console_manager.py WebSocket connections

## Architecture Details

### ReAct Loop

The agent uses a Reason-Act-Observe-Repeat pattern:

1. **Reason**: LLM analyzes user request and current topology
2. **Act**: Calls appropriate tools (create_node, configure_device, etc.)
3. **Observe**: Receives tool results
4. **Repeat**: LLM decides next action or completes response

### Tool Calling

Tools are defined using Claude's function calling format:
```python
{
    "name": "create_node",
    "description": "Create a network device",
    "input_schema": {
        "type": "object",
        "properties": {
            "template_name": {"type": "string"},
            "name": {"type": "string"}
        }
    }
}
```

The LLM calls tools as needed, and the ToolExecutor wraps GNS3 functionality.

### Context Injection

Before each LLM request, the ContextEngine injects:
- Current topology (nodes, links, statuses)
- Available device templates
- Project information

This allows the AI to understand what exists before making changes.

## Development

### Adding New Tools

1. Define tool schema in `gns3/ai/tools/*.py`:
```python
MY_TOOL = {
    "name": "my_tool",
    "description": "What it does",
    "input_schema": {...}
}
```

2. Add to `gns3/ai/tools/__init__.py`:
```python
ALL_TOOLS.append(MY_TOOL)
```

3. Implement handler in `gns3/ai/executor.py`:
```python
def _handle_my_tool(self, params: Dict) -> Dict:
    # Implementation
    return {"success": True, "result": ...}
```

### Testing

Test the AI agent with:
```bash
# Set test API key (choose one)
export OPENAI_API_KEY='your-openai-key'
# OR
export ANTHROPIC_API_KEY='your-anthropic-key'

# Run GNS3 in test project
python3 -m gns3
```

## Networking Knowledge

The AI agent has deep knowledge of:

### Cisco IOS
- Basic configuration (hostname, interfaces, etc.)
- Routing protocols (OSPF, BGP, EIGRP, RIP)
- Switching (VLANs, trunks, STP)
- ACLs (standard and extended)
- NAT/PAT
- Common show commands

### Best Practices
- /30 subnets for point-to-point links
- /32 loopbacks for router IDs
- Consistent naming conventions
- Interface descriptions
- Save configurations after changes

### Configuration Templates
Pre-defined templates in `gns3/ai/prompts/templates.py`:
- OSPF basic configuration
- BGP peering
- VLAN setup
- Router-on-a-stick
- NAT/PAT

## Troubleshooting

### "AI Agent is not configured"
- Set OPENAI_API_KEY or ANTHROPIC_API_KEY environment variable
- Restart GNS3

### "HTTPX library is required"
```bash
pip install httpx qasync
```

### Agent not responding
- Check GNS3 logs in console
- Verify API key is valid
- Check network connectivity to api.openai.com or api.anthropic.com

### Tools failing
- Ensure GNS3 server is running
- Check that project is open
- Verify templates are available

## Future Enhancements

### Short Term
- [ ] Implement WebSocket console connections
- [ ] Add visual highlighting when AI creates nodes
- [ ] Show configuration diffs before applying
- [ ] Add undo/redo for AI actions

### Long Term
- [ ] Support for more network OS (JunOS, Arista, etc.)
- [ ] Network diagram export and documentation
- [ ] Security best practices checker
- [ ] Performance optimization suggestions
- [ ] Integration with network automation tools (Ansible, Nornir)

## License

Copyright (C) 2026 GNS3 Technologies Inc.

This program is free software under GNU General Public License v3.

## Contributing

Contributions welcome! Key areas:
1. Console manager WebSocket implementation
2. Additional tool definitions
3. Enhanced networking knowledge in system prompt
4. UI/UX improvements
5. Test coverage

## Credits

Inspired by Cursor's AI-powered code editor approach, adapted for network engineering with GNS3.
