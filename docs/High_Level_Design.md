# High-level design

The system separates request generation, building simulation and allocation.
The three components exchange defined data rather than sharing internal
implementation details. The simulator is responsible for time and physical
execution; the allocation component decides where cars go and which riders
they serve. The same allocation logic is compiled for two execution targets.

## Components and communication

```mermaid
flowchart LR
    Config["Building configuration (JSON)"] --> Gen["Request generator (Python)"]
    Config --> Sim["Building simulator (Python)"]
    Sim -->|"advance(t), loopback TCP/JSON"| Gen
    Gen -->|"requests.csv, flushed on advance"| Sim
    Sim -->|"requests, state, plan / boarding RPC"| Adapter{"Execution target"}
    Adapter -->|"Loopback TCP / JSON"| PC["PC adapter (Python)"]
    PC <-->|"Process pipes"| Native["Native C++ Core (PC)"]
    Adapter <-->|"Wi-Fi TCP / JSON"| ESP["ESP32 firmware + C++ Core"]
    Sim --> UI["3D GUI / headless runner"]
    Sim --> Logs["Session CSVs and benchmarks"]
    Native -. "Same allocation code" .- ESP
```

| Component | Responsibilities |
| --- | --- |
| Request generator | Produce seeded arrival timestamps and feasible origin–destination pairs; write requests to CSV as simulated time advances. |
| Building simulator | Maintain car positions, phases, waiting passengers and capacity state; advance fixed simulation steps; execute returned plans; send feedback and save metrics. |
| Allocation core | Choose compatible elevators, store assigned jobs, select next stops and determine boarding; use a selected scheduling policy. |
| Platform adapters | Transform transport messages into shared C++ operations. The PC adapter starts a native executable; ESP32 firmware handles JSON directly. |
| Desktop GUI | Visualize the simulated building and passenger state; control speed, pause and request generation. Rendering does not determine allocation or movement. |
| Session manager | Isolate each run and synchronize the generated input in parallel comparisons; write aggregate rankings. |
| Research tools | Train optional policy models offline, define reproducible experiment grids and evaluate the outputs. Not required for normal inference. |

## Deployment

In local mode, the simulator spawns a generator server and a local allocator
server. The latter starts the C++ executable and translates JSON RPCs into
its text-based stdin/stdout protocol. Every comparison participant has its own
allocator state. In ESP32 mode, the simulator still runs on the PC, but
the allocation RPCs go directly to the board over TCP port 8765. The board
uses the same `Core` class and routing headers as the native executable.

The simulator controls the simulated clock in both modes. Speed affects
how quickly it issues simulation steps, generator advances and allocation
calls; neither component relies on an independent wall-clock arrival rate.
Headless mode advances as quickly as processing and communication permit.

## Typical online request lifecycle

```mermaid
sequenceDiagram
    participant G as Request generator
    participant S as Simulator
    participant A as Allocator
    S->>G: advance(simulated time)
    G-->>S: RPC acknowledgement
    S->>S: Read new request rows from CSV
    S->>A: request(id, time, src, dst)
    A-->>S: Assigned elevator ID
    S->>A: plan(elevator ID)
    A-->>S: Ordered stop(s)
    S->>S: Move and open doors
    opt Dynamic boarding policy
        S->>A: boarding(elevator ID, floor, time)
        A-->>S: Drop and pickup lists
    end
    S->>S: Log passenger events and apply handling time
    opt Completion notification needed
        S->>A: complete(elevator ID, dropped requests)
    end
    S->>A: state(elevator position, queue, occupancy)
    Note over S,A: Repeat until all requests finish
```

Requests are not preassigned by the generator. The allocator selects a car
when the call arrives; a passenger then remains waiting at the source until
that allocated car admits them. Dynamic policies may revise subsequent route
choices and admit eligible newly arrived passengers at boarding time.

## Modularity and design trade-offs

The shared contract is published in [CONTRACT.md](CONTRACT.md) with the
machine-readable [JSON schema](../shared/elevator-contract.schema.json).
It defines the building configuration and the request, response, state and
passenger event records. Additional RPC commands support routing, boarding
and profiling. These are described in [Low-level design](Low_Level_Design.md).

A new simulator or GUI can reuse the request generator, configuration and
allocator if it maintains that protocol, the same event timing conventions
and compatible state updates. The simulator currently recognizes several
algorithm families for optimized state reporting, standby handling and policy statistics; adding
new core modes requires registering them and updating those capabilities
where appropriate. There is no hardcoded building size in the core policies.

Using C++ for both targets eliminates the need to maintain two independent
allocation implementations. It does not guarantee identical floating-point
decisions or identical runtime on the two platforms. The experimental
comparison and physical-board profiling are documented separately.
