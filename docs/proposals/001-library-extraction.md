# Proposal 001: Extract gaia-free as Standalone Library

**Status**: Draft
**Author**: Claude
**Created**: 2024-12-13
**Target**: Q1 2025

## Executive Summary

This proposal outlines a strategy to transform `gaia-free` from a tightly-coupled component into a standalone library that `gaia-private` consumes as a dependency. The goal is to enable `gaia-free` to build independently while maintaining full functionality when integrated with `gaia-private`.

## Problem Statement

Currently, `gaia-free` has **112+ files** that import from `gaia_private`, creating a circular dependency:
- `gaia-free` cannot build without `gaia_private` present
- Changes to `gaia_private` can break `gaia-free` unexpectedly
- Testing `gaia-free` in isolation is impossible
- Open-sourcing `gaia-free` requires shipping proprietary code or breaking imports

## Goals

1. **Independence**: `gaia-free` builds and runs standalone with stub implementations
2. **Extensibility**: `gaia-private` plugs in via a clean registry/interface pattern
3. **Type Safety**: Full type checking works in both configurations
4. **Minimal Disruption**: Incremental migration path, not a big-bang rewrite

## Non-Goals

- Refactoring `gaia-private` internal architecture
- Changing the public API contract
- Performance optimization (this is architectural only)

---

## Current Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      gaia-private                            │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────────────────┐│
│  │   agents/   │ │ session/    │ │    orchestration/       ││
│  │ - scene     │ │ - manager   │ │    - orchestrator       ││
│  │ - combat    │ │ - registry  │ │    - router             ││
│  │ - generators│ │ - storage   │ │                         ││
│  │ - utility   │ │ - models    │ │                         ││
│  └─────────────┘ └─────────────┘ └─────────────────────────┘│
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────────────────┐│
│  │  prompts/   │ │  models/    │ │     extraction/         ││
│  │ - service   │ │ - combat    │ │                         ││
│  │ - db_models │ │ - agent_io  │ │                         ││
│  └─────────────┘ └─────────────┘ └─────────────────────────┘│
└───────────────────────────▲─────────────────────────────────┘
                            │ 112+ imports
┌───────────────────────────┴─────────────────────────────────┐
│                       gaia-free                              │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────────────────┐│
│  │    api/     │ │ mechanics/  │ │      connection/        ││
│  │ - routes    │ │ - combat    │ │      - websocket        ││
│  │ - middleware│ │ - campaign  │ │      - socketio         ││
│  │ - schemas   │ │ - character │ │                         ││
│  └─────────────┘ └─────────────┘ └─────────────────────────┘│
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────────────────┐│
│  │   infra/    │ │  services/  │ │       models/           ││
│  │ - storage   │ │             │ │                         ││
│  │ - image     │ │             │ │                         ││
│  │ - audio     │ │             │ │                         ││
│  │ - llm       │ │             │ │                         ││
│  └─────────────┘ └─────────────┘ └─────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

### Dependency Analysis

| Category | Imports | Files Affected | Can Move to gaia-free? |
|----------|---------|----------------|------------------------|
| Session Storage | 7 | 6 files | ✅ Yes |
| Session Models | 8 | 7 files | ✅ Yes |
| Session Registry | 3 | 3 files | ✅ Yes |
| Session Manager | 5 | 4 files | ⚠️ Interface needed |
| Room Service | 4 | 4 files | ⚠️ Interface needed |
| Combat Models | 15 | 8 files | ✅ Yes |
| Orchestrator | 4 | 3 files | ❌ Interface only |
| AI Agents | 8 | 5 files | ❌ Interface only |
| Prompts | 4 | 1 file | ❌ Interface only |
| Logging Config | 1 | 1 file | ✅ Yes |

---

## Proposed Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      gaia-private                            │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐│
│  │              Implements Protocols                        ││
│  │  - OrchestratorImpl → OrchestratorProtocol              ││
│  │  - SessionManagerImpl → SessionManagerProtocol          ││
│  │  - SummarizerAgentImpl → SummarizerProtocol             ││
│  │  - ImageGeneratorImpl → ImageGeneratorProtocol          ││
│  │  - PlayerOptionsImpl → PlayerOptionsProtocol            ││
│  │  - PromptServiceImpl → PromptServiceProtocol            ││
│  └─────────────────────────────────────────────────────────┘│
│                            │                                 │
│                    registers with                            │
│                            ▼                                 │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────┴────────────────────────────────┐
│                       gaia (library)                         │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐│
│  │                   NEW: interfaces/                       ││
│  │  - OrchestratorProtocol      - SummarizerProtocol       ││
│  │  - SessionManagerProtocol    - ImageGeneratorProtocol   ││
│  │  - RoomServiceProtocol       - PlayerOptionsProtocol    ││
│  │  - PromptServiceProtocol                                ││
│  └─────────────────────────────────────────────────────────┘│
│  ┌─────────────────────────────────────────────────────────┐│
│  │                   NEW: registry.py                       ││
│  │  ServiceRegistry - central DI container                 ││
│  └─────────────────────────────────────────────────────────┘│
│  ┌─────────────────────────────────────────────────────────┐│
│  │             MOVED FROM gaia_private:                     ││
│  │  session/                    models/combat/              ││
│  │  - session_models.py         - agent_io/                ││
│  │  - session_storage.py          - initiation.py          ││
│  │  - session_registry.py         - fight/                 ││
│  │  - logging_config.py         - character/               ││
│  └─────────────────────────────────────────────────────────┘│
│  ┌─────────────────────────────────────────────────────────┐│
│  │                   NEW: stubs/                            ││
│  │  Default implementations for standalone operation        ││
│  └─────────────────────────────────────────────────────────┘│
│  ┌─────────────────────────────────────────────────────────┐│
│  │              EXISTING (unchanged):                       ││
│  │  api/ mechanics/ connection/ infra/ services/ models/   ││
│  └─────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

---

## Detailed Design

### 1. Protocol Definitions

Create `backend/src/gaia/interfaces/` with typed protocols:

```python
# backend/src/gaia/interfaces/__init__.py
"""Extension points for gaia library."""

from .orchestration import OrchestratorProtocol
from .session import SessionManagerProtocol, RoomServiceProtocol
from .agents import (
    SummarizerProtocol,
    ImageGeneratorProtocol,
    PlayerOptionsProtocol,
    VisualNarratorProtocol,
    SceneAnalyzerProtocol,
)
from .prompts import PromptServiceProtocol

__all__ = [
    "OrchestratorProtocol",
    "SessionManagerProtocol",
    "RoomServiceProtocol",
    "SummarizerProtocol",
    "ImageGeneratorProtocol",
    "PlayerOptionsProtocol",
    "VisualNarratorProtocol",
    "SceneAnalyzerProtocol",
    "PromptServiceProtocol",
]
```

```python
# backend/src/gaia/interfaces/orchestration.py
"""Orchestration protocols."""

from typing import Protocol, AsyncIterator, Dict, Any, Optional

class OrchestratorProtocol(Protocol):
    """Main campaign orchestration interface."""

    async def start_new_campaign(self, *, blank: bool = False) -> Dict[str, Any]:
        """Start a new campaign and return initial state."""
        ...

    async def activate_campaign(self, session_id: str) -> bool:
        """Load an existing campaign. Returns True if successful."""
        ...

    async def process_message(
        self,
        message: str,
        *,
        user_id: Optional[str] = None,
        character_id: Optional[str] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """Process a player message and yield response chunks."""
        ...

    @property
    def campaign_id(self) -> Optional[str]:
        """Current campaign ID."""
        ...
```

```python
# backend/src/gaia/interfaces/session.py
"""Session management protocols."""

from typing import Protocol, Optional, Dict, Any, Tuple, Set
from datetime import datetime

class SessionNotFoundError(Exception):
    """Raised when a session cannot be found."""
    pass

class SessionContextProtocol(Protocol):
    """Session context with orchestrator."""
    session_id: str
    campaign_id: str
    last_accessed: datetime

    def touch(self) -> None:
        """Update last access time."""
        ...

class SessionManagerProtocol(Protocol):
    """Manages active gameplay sessions."""

    async def create_session(
        self, *, blank: bool = False
    ) -> Tuple[SessionContextProtocol, Dict[str, Any]]:
        """Create a new session."""
        ...

    async def get_or_create(self, session_id: str) -> SessionContextProtocol:
        """Get existing session or load from storage."""
        ...

    async def remove(self, session_id: str) -> bool:
        """Remove session from memory."""
        ...

class RoomServiceProtocol(Protocol):
    """Room and seat management."""

    def create_room(
        self, campaign_id: str, owner_user_id: str, max_player_seats: int = 4
    ) -> None:
        """Create seats for a new campaign."""
        ...

    def get_room_state(self, campaign_id: str) -> Any:
        """Get complete room state."""
        ...

    def occupy_seat(self, seat_id: str, user_id: str) -> Any:
        """Occupy a seat."""
        ...
```

```python
# backend/src/gaia/interfaces/agents.py
"""Agent protocols."""

from typing import Protocol, Dict, Any, List, Optional

class SummarizerProtocol(Protocol):
    """Campaign summarization."""

    async def summarize(
        self,
        content: str,
        *,
        max_length: Optional[int] = None,
    ) -> str:
        """Summarize campaign content."""
        ...

class ImageGeneratorProtocol(Protocol):
    """Image generation for portraits and scenes."""

    async def generate(
        self,
        prompt: str,
        *,
        style: Optional[str] = None,
        size: Optional[str] = None,
    ) -> bytes:
        """Generate an image from prompt."""
        ...

class PlayerOptionsProtocol(Protocol):
    """Generate player action options."""

    async def generate_options(
        self,
        context: Dict[str, Any],
        *,
        max_options: int = 4,
    ) -> List[Dict[str, Any]]:
        """Generate action options for a player."""
        ...

class VisualNarratorProtocol(Protocol):
    """Generate visual scene descriptions."""

    async def describe_scene(
        self,
        scene_context: Dict[str, Any],
    ) -> str:
        """Generate visual description for image generation."""
        ...

class SceneAnalyzerProtocol(Protocol):
    """Analyze scenes for structured data."""

    async def analyze(
        self,
        scene_text: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Extract structured data from scene."""
        ...
```

```python
# backend/src/gaia/interfaces/prompts.py
"""Prompt service protocol."""

from typing import Protocol, Optional, List, Dict, Any

class PromptServiceProtocol(Protocol):
    """Prompt management service."""

    def get_prompt(self, name: str) -> Optional[str]:
        """Get a prompt by name."""
        ...

    def list_prompts(self) -> List[Dict[str, Any]]:
        """List all available prompts."""
        ...

    def save_prompt(self, name: str, content: str) -> None:
        """Save or update a prompt."""
        ...
```

### 2. Service Registry

```python
# backend/src/gaia/registry.py
"""Central service registry for dependency injection."""

from __future__ import annotations

import logging
from typing import TypeVar, Type, Optional, Callable, Dict, Any

logger = logging.getLogger(__name__)

T = TypeVar('T')

class ServiceRegistry:
    """
    Singleton registry for pluggable service implementations.

    Usage:
        # Register an implementation
        registry.register(OrchestratorProtocol, MyOrchestrator())

        # Or register a factory for lazy instantiation
        registry.register_factory(OrchestratorProtocol, lambda: MyOrchestrator())

        # Retrieve implementation
        orchestrator = registry.get(OrchestratorProtocol)

        # Or require (raises if not registered)
        orchestrator = registry.require(OrchestratorProtocol)
    """

    _instance: Optional[ServiceRegistry] = None

    def __new__(cls) -> ServiceRegistry:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._services: Dict[Type, Any] = {}
            cls._instance._factories: Dict[Type, Callable[[], Any]] = {}
            cls._instance._initialized = False
        return cls._instance

    def register(self, protocol: Type[T], implementation: T) -> None:
        """Register a concrete implementation for a protocol."""
        self._services[protocol] = implementation
        logger.debug("Registered %s implementation", protocol.__name__)

    def register_factory(
        self, protocol: Type[T], factory: Callable[[], T]
    ) -> None:
        """Register a factory function for lazy instantiation."""
        self._factories[protocol] = factory
        logger.debug("Registered %s factory", protocol.__name__)

    def get(self, protocol: Type[T]) -> Optional[T]:
        """
        Get the registered implementation.

        If a factory is registered but not yet instantiated,
        creates the instance and caches it.

        Returns None if no implementation is registered.
        """
        if protocol in self._services:
            return self._services[protocol]

        if protocol in self._factories:
            logger.debug("Creating %s from factory", protocol.__name__)
            impl = self._factories[protocol]()
            self._services[protocol] = impl
            return impl

        return None

    def require(self, protocol: Type[T]) -> T:
        """
        Get implementation or raise RuntimeError if not registered.

        Use this when the service is required for operation.
        """
        impl = self.get(protocol)
        if impl is None:
            raise RuntimeError(
                f"No implementation registered for {protocol.__name__}. "
                f"Ensure gaia-private is installed and initialized, or "
                f"register a stub implementation."
            )
        return impl

    def is_registered(self, protocol: Type[T]) -> bool:
        """Check if a protocol has an implementation registered."""
        return protocol in self._services or protocol in self._factories

    def clear(self) -> None:
        """Clear all registrations. Useful for testing."""
        self._services.clear()
        self._factories.clear()
        self._initialized = False

    @property
    def initialized(self) -> bool:
        """Check if the registry has been initialized with implementations."""
        return self._initialized

    def mark_initialized(self) -> None:
        """Mark registry as initialized (called by gaia-private)."""
        self._initialized = True


# Global singleton instance
registry = ServiceRegistry()
```

### 3. Stub Implementations

```python
# backend/src/gaia/stubs/__init__.py
"""
Stub implementations for standalone operation.

These provide minimal functionality when gaia-private is not available.
"""

from .orchestration import StubOrchestrator
from .session import StubSessionManager
from .agents import (
    StubSummarizer,
    StubImageGenerator,
    StubPlayerOptions,
)

__all__ = [
    "StubOrchestrator",
    "StubSessionManager",
    "StubSummarizer",
    "StubImageGenerator",
    "StubPlayerOptions",
]
```

```python
# backend/src/gaia/stubs/orchestration.py
"""Stub orchestrator for standalone operation."""

from typing import AsyncIterator, Dict, Any, Optional
import uuid

class StubOrchestrator:
    """
    Minimal orchestrator that returns static responses.

    Useful for:
    - Testing gaia-free in isolation
    - Running frontend development without AI
    - Demonstrating the API structure
    """

    def __init__(self):
        self._campaign_id: Optional[str] = None

    async def start_new_campaign(self, *, blank: bool = False) -> Dict[str, Any]:
        self._campaign_id = f"stub_{uuid.uuid4().hex[:8]}"
        return {
            "campaign_id": self._campaign_id,
            "message": "Welcome to the stub campaign! AI features require gaia-private.",
            "type": "dm_message",
        }

    async def activate_campaign(self, session_id: str) -> bool:
        self._campaign_id = session_id
        return True

    async def process_message(
        self,
        message: str,
        *,
        user_id: Optional[str] = None,
        character_id: Optional[str] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        yield {
            "type": "dm_message",
            "content": f"[Stub] Received: {message}. AI responses require gaia-private.",
        }

    @property
    def campaign_id(self) -> Optional[str]:
        return self._campaign_id
```

```python
# backend/src/gaia/stubs/session.py
"""Stub session management."""

from typing import Dict, Any, Tuple, Optional
from datetime import datetime, timezone
from dataclasses import dataclass, field
import asyncio

from gaia.stubs.orchestration import StubOrchestrator

@dataclass
class StubSessionContext:
    """Minimal session context."""
    session_id: str
    campaign_id: str
    orchestrator: StubOrchestrator
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_accessed: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def touch(self) -> None:
        self.last_accessed = datetime.now(timezone.utc)

class StubSessionManager:
    """In-memory session manager for standalone operation."""

    def __init__(self):
        self._sessions: Dict[str, StubSessionContext] = {}
        self._lock = asyncio.Lock()

    async def create_session(
        self, *, blank: bool = False
    ) -> Tuple[StubSessionContext, Dict[str, Any]]:
        orchestrator = StubOrchestrator()
        result = await orchestrator.start_new_campaign(blank=blank)
        campaign_id = result["campaign_id"]

        context = StubSessionContext(
            session_id=campaign_id,
            campaign_id=campaign_id,
            orchestrator=orchestrator,
        )

        async with self._lock:
            self._sessions[campaign_id] = context

        return context, result

    async def get_or_create(self, session_id: str) -> StubSessionContext:
        async with self._lock:
            if session_id in self._sessions:
                ctx = self._sessions[session_id]
                ctx.touch()
                return ctx

        # Create new for unknown sessions
        ctx, _ = await self.create_session()
        return ctx

    async def remove(self, session_id: str) -> bool:
        async with self._lock:
            return self._sessions.pop(session_id, None) is not None
```

```python
# backend/src/gaia/stubs/agents.py
"""Stub agent implementations."""

from typing import Dict, Any, List, Optional

class StubSummarizer:
    """Returns truncated content as 'summary'."""

    async def summarize(
        self,
        content: str,
        *,
        max_length: Optional[int] = None,
    ) -> str:
        limit = max_length or 500
        if len(content) <= limit:
            return content
        return content[:limit] + "..."

class StubImageGenerator:
    """Returns a placeholder image."""

    # 1x1 transparent PNG
    PLACEHOLDER = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
        b'\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
        b'\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01'
        b'\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
    )

    async def generate(
        self,
        prompt: str,
        *,
        style: Optional[str] = None,
        size: Optional[str] = None,
    ) -> bytes:
        return self.PLACEHOLDER

class StubPlayerOptions:
    """Returns generic action options."""

    async def generate_options(
        self,
        context: Dict[str, Any],
        *,
        max_options: int = 4,
    ) -> List[Dict[str, Any]]:
        return [
            {"id": "1", "text": "Look around", "type": "explore"},
            {"id": "2", "text": "Talk to someone", "type": "dialog"},
            {"id": "3", "text": "Move forward", "type": "movement"},
            {"id": "4", "text": "Wait", "type": "wait"},
        ][:max_options]
```

### 4. Auto-Registration

```python
# backend/src/gaia/stubs/auto_register.py
"""Auto-register stubs when gaia-private is not available."""

import logging
from gaia.registry import registry
from gaia.interfaces import (
    OrchestratorProtocol,
    SessionManagerProtocol,
    SummarizerProtocol,
    ImageGeneratorProtocol,
    PlayerOptionsProtocol,
)

logger = logging.getLogger(__name__)

def register_stubs() -> None:
    """Register stub implementations for all protocols."""
    from gaia.stubs import (
        StubOrchestrator,
        StubSessionManager,
        StubSummarizer,
        StubImageGenerator,
        StubPlayerOptions,
    )

    registry.register_factory(OrchestratorProtocol, StubOrchestrator)
    registry.register_factory(SessionManagerProtocol, StubSessionManager)
    registry.register_factory(SummarizerProtocol, StubSummarizer)
    registry.register_factory(ImageGeneratorProtocol, StubImageGenerator)
    registry.register_factory(PlayerOptionsProtocol, StubPlayerOptions)

    logger.info("Registered stub implementations (gaia-private not available)")

def ensure_initialized() -> None:
    """
    Ensure registry is initialized.

    If gaia-private hasn't registered implementations,
    fall back to stubs.
    """
    if not registry.initialized:
        try:
            # Try to import gaia-private (will auto-register if available)
            import gaia_private  # noqa: F401
        except ImportError:
            logger.info("gaia-private not available, using stubs")
            register_stubs()
            registry.mark_initialized()
```

---

## Migration Plan

### Phase 1: Infrastructure (Week 1-2)

**Move data models and utilities from gaia_private to gaia-free:**

| Source | Destination | Lines |
|--------|-------------|-------|
| `gaia_private/session/session_models.py` | `gaia/session/session_models.py` | 183 |
| `gaia_private/session/session_storage.py` | `gaia/session/session_storage.py` | 309 |
| `gaia_private/session/session_registry.py` | `gaia/session/session_registry.py` | 1080 |
| `gaia_private/session/logging_config.py` | `gaia/session/logging_config.py` | 89 |
| `gaia_private/models/combat/agent_io/*` | `gaia/models/combat/agent_io/*` | ~800 |
| `gaia_private/models/combat/character/*` | `gaia/models/combat/character/*` | ~200 |

**Update imports in both repos to point to new locations.**

### Phase 2: Interface Layer (Week 2-3)

1. Create `gaia/interfaces/` with all Protocol definitions
2. Create `gaia/registry.py` with ServiceRegistry
3. Create `gaia/stubs/` with default implementations
4. Add `ensure_initialized()` call to app startup

### Phase 3: Refactor Imports (Week 3-4)

Update gaia-free files to use registry pattern:

```python
# Before
from gaia_private.orchestration.orchestrator import Orchestrator
orchestrator = Orchestrator()

# After
from gaia.registry import registry
from gaia.interfaces import OrchestratorProtocol
orchestrator = registry.require(OrchestratorProtocol)
```

**Files requiring updates (26 production files):**

| File | Imports to Convert |
|------|-------------------|
| `api/app.py` | Orchestrator, SessionManager, SessionRegistry, setup_logging |
| `api/routes/chat.py` | SessionNotFoundError |
| `api/routes/room.py` | RoomService, session_models |
| `api/routes/campaigns.py` | session_models, RoomService |
| `api/routes/prompts.py` | PromptService, Prompt |
| `api/routes/combat.py` | AgentCombatResponse |
| `api/routes/debug.py` | SessionManager, Orchestrator |
| `api/routes/internal.py` | ParallelSceneAnalyzer, ContextManager, etc. |
| `api/routes/scene_images.py` | VisualNarratorAgent |
| `api/middleware/room_access.py` | session_models |
| `connection/socketio_server.py` | SessionRegistry, session_models |
| `connection/websocket/campaign_broadcaster.py` | session_models, RoomService |
| `services/player_options_service.py` | PlayerOptionsAgents |
| `engine/response_handler.py` | DEFAULT_CONFIG, AgentRole |
| `mechanics/campaign/campaign_summarizer.py` | SummarizerAgent |
| `mechanics/campaign/simple_campaign_manager.py` | SessionStorage |
| `mechanics/character/character_manager.py` | CharacterExtractorResult |
| `mechanics/character/portrait_generator.py` | ImageGeneratorAgent |
| `mechanics/character/*_storage.py` | SessionStorage |
| `mechanics/combat/*.py` | Combat models |
| `infra/storage/campaign_store.py` | SessionStorage |
| `infra/image/*.py` | SessionStorage |
| `agents/__init__.py` | Agent re-exports |
| `models/combat/persistence/combat_session.py` | BattlefieldConfig |

### Phase 4: gaia-private Integration (Week 4-5)

Create initialization module in gaia-private:

```python
# gaia_private/__init__.py
"""Initialize gaia-private and register with gaia library."""

from gaia.registry import registry
from gaia.interfaces import (
    OrchestratorProtocol,
    SessionManagerProtocol,
    RoomServiceProtocol,
    SummarizerProtocol,
    ImageGeneratorProtocol,
    PlayerOptionsProtocol,
    VisualNarratorProtocol,
    SceneAnalyzerProtocol,
    PromptServiceProtocol,
)

def _register_implementations():
    """Register all gaia-private implementations."""
    from gaia_private.orchestration.orchestrator import Orchestrator
    from gaia_private.session.session_manager import SessionManager
    from gaia_private.session.room_service import RoomService
    from gaia_private.agents.utility.summarizer import SummarizerAgent
    from gaia_private.agents.generators.image_generator import ImageGeneratorAgent
    from gaia_private.agents.scene import (
        ActivePlayerOptionsAgent,
        VisualNarratorAgent,
    )
    from gaia_private.agents.scene_analyzer.parallel_scene_analyzer import (
        ParallelSceneAnalyzer,
    )
    from gaia_private.prompts.prompt_service import PromptService

    registry.register_factory(OrchestratorProtocol, Orchestrator)
    registry.register_factory(SessionManagerProtocol, SessionManager)
    registry.register_factory(RoomServiceProtocol, RoomService)
    registry.register_factory(SummarizerProtocol, SummarizerAgent)
    registry.register_factory(ImageGeneratorProtocol, ImageGeneratorAgent)
    registry.register_factory(PlayerOptionsProtocol, ActivePlayerOptionsAgent)
    registry.register_factory(VisualNarratorProtocol, VisualNarratorAgent)
    registry.register_factory(SceneAnalyzerProtocol, ParallelSceneAnalyzer)
    registry.register_factory(PromptServiceProtocol, PromptService)

    registry.mark_initialized()

# Auto-register on import
_register_implementations()
```

### Phase 5: Packaging (Week 5-6)

Update `pyproject.toml` files:

```toml
# gaia-free/pyproject.toml
[project]
name = "gaia"
version = "1.0.0"
description = "GAIA game engine library"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.100.0",
    "sqlalchemy>=2.0.0",
    "pydantic>=2.0.0",
    "python-socketio>=5.0.0",
    # ... other infrastructure deps
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "pytest-asyncio>=0.21.0",
    "mypy>=1.0.0",
]
```

```toml
# gaia-private/pyproject.toml
[project]
name = "gaia-private"
version = "1.0.0"
description = "GAIA AI agents and orchestration"
requires-python = ">=3.11"
dependencies = [
    "gaia>=1.0.0",  # The library
    "openai>=1.0.0",
    "anthropic>=0.20.0",
    # ... AI provider deps
]
```

### Phase 6: Test Migration (Week 6-7)

1. Update test imports to use new locations
2. Add test fixtures that register stubs
3. Create integration tests that verify both configurations
4. Update CI/CD to test both standalone and integrated modes

---

## File Changes Summary

### New Files in gaia-free

```
backend/src/gaia/
├── interfaces/
│   ├── __init__.py
│   ├── orchestration.py
│   ├── session.py
│   ├── agents.py
│   └── prompts.py
├── registry.py
├── stubs/
│   ├── __init__.py
│   ├── orchestration.py
│   ├── session.py
│   ├── agents.py
│   └── auto_register.py
└── session/                    # MOVED from gaia_private
    ├── __init__.py
    ├── session_models.py
    ├── session_storage.py
    ├── session_registry.py
    └── logging_config.py
```

### Files to Modify in gaia-free

26 production files + 99 test files (see Phase 3)

### Files to Modify in gaia-private

1. `__init__.py` - Add auto-registration
2. Update internal imports for moved modules
3. Implement protocols on existing classes (may require minor refactoring)

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Breaking changes during migration | High | Feature flag to switch between old/new import paths |
| Type checking complexity | Medium | Comprehensive Protocol definitions with runtime_checkable |
| Performance overhead from registry | Low | Factory pattern with caching, negligible overhead |
| Test coverage gaps | Medium | Parallel test runs in both modes during migration |
| Import cycles | Medium | Lazy imports in registry, careful dependency ordering |

---

## Success Criteria

1. **Build Independence**: `pip install gaia` works without gaia-private
2. **Full Functionality**: All features work when gaia-private is installed
3. **Type Safety**: `mypy --strict` passes on both repos
4. **Test Coverage**: >90% coverage in both standalone and integrated modes
5. **No Regressions**: All existing tests pass after migration

---

## Timeline

| Week | Phase | Deliverable |
|------|-------|-------------|
| 1-2 | Infrastructure | Models and utilities moved |
| 2-3 | Interface Layer | Protocols and registry created |
| 3-4 | Import Refactor | gaia-free uses registry |
| 4-5 | Integration | gaia-private registers implementations |
| 5-6 | Packaging | Separate pip packages |
| 6-7 | Testing | Full test coverage both modes |

**Total: 7 weeks**

---

## Appendix A: Complete Import Inventory

See [Appendix A: Import Inventory](./001-appendix-a-imports.md) for the full list of 112 files with their imports.

## Appendix B: Protocol Reference

See [Appendix B: Protocol Reference](./001-appendix-b-protocols.md) for complete Protocol definitions with all methods and types.
