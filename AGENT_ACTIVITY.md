# Agent Activity Feature

Added Feb 11, 2026 - Monitors Hunch and Volt agents in real-time.

## What It Shows

### Hunch (🎲 Prediction Markets)
- **Cash:** Current portfolio cash balance
- **Positions:** Number of open positions
- **Last Active:** Time since last session activity
- **Status:** Active (if positions > 0) or Idle

**Data Source:**
- Portfolio: `/root/polymarket-intel/data/paper_portfolio.json`
- Last Active: Session snapshots from usage.db

### Volt (⚡ Crypto Trading)
- **Cash:** Current portfolio cash balance
- **Holdings:** Number of crypto holdings
- **Last Active:** Time since last analysis
- **Status:** Active (if holdings > 0) or Idle

**Data Source:**
- Portfolio: `/root/volt-intel/data/paper_portfolio.json`
- Last Analysis: Latest analysis file timestamp

## API Endpoint

**GET /api/agents**

Returns array of agent status objects:

```json
[
  {
    "name": "Hunch",
    "icon": "🎲",
    "type": "prediction_markets",
    "status": "active",
    "cash": 2106.54,
    "positions": 11,
    "last_active": "2026-02-09T21:45:29.845798"
  },
  {
    "name": "Volt",
    "icon": "⚡",
    "type": "crypto_trading",
    "status": "idle",
    "cash": 10000,
    "holdings": 0,
    "timestamp": "2026-02-11T06:17:00-08:00"
  }
]
```

## Adding New Agents

To add monitoring for additional agents, edit `server.py` and update the `get_agent_status()` function:

```python
def get_agent_status():
    agents = []
    
    # Your new agent
    new_agent_data = {
        "name": "AgentName",
        "icon": "🔮",
        "type": "agent_type",
        "status": "unknown"
    }
    
    # Add your data collection logic here
    # ...
    
    agents.append(new_agent_data)
    return agents
```

The frontend will automatically render new agents in the grid.

## Visual Design

- **Active agents:** Green border + "ACTIVE" badge
- **Idle agents:** Gray border + "IDLE" badge
- **Hover effect:** Orange border + slight lift
- **Cards:** Responsive grid layout (auto-fit, min 200px)

## Auto-Refresh

The agent activity section refreshes every 60 seconds along with usage stats and task lists.

To refresh manually, reload the page.

## Future Enhancements

Potential additions:
- Recent activity timeline per agent
- Error/alert indicators
- Performance metrics
- Click-through to agent-specific dashboards
- Configurable refresh intervals
- Agent activity charts/graphs
