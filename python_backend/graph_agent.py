"""
SmolAgents CodeAgent for KNOT graph reasoning.
Provides tools to query the knowledge graph and perform computational analysis.
"""
import os
import json
import traceback
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

# We use the Groq client directly for the agent's reasoning since
# smolagents' LiteLLMModel requires litellm which we have installed.
from smolagents import CodeAgent, Tool, LiteLLMModel


def get_llm_model() -> LiteLLMModel:
    """Create a LiteLLM model pointing to Groq."""
    model_id = os.getenv("LLM_MODEL", "groq/llama-3.3-70b-versatile")
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY must be set in .env")
    return LiteLLMModel(model_id=model_id, api_key=api_key)


class GraphQueryTool(Tool):
    """Tool that queries KNOT's knowledge graph stored in Supabase."""
    name = "query_knowledge_graph"
    description = (
        "Query the knowledge graph to find entities and their relationships. "
        "Pass a query type and optional filters. "
        "query_type can be: 'entities', 'relationships', 'entity_by_id', 'connected_entities'. "
        "filters is a JSON string with optional keys like 'label', 'entity_id', 'relation_type'."
    )
    inputs = {
        "query_type": {
            "type": "string",
            "description": "Type of query: 'entities', 'relationships', 'entity_by_id', 'connected_entities'"
        },
        "filters": {
            "type": "string",
            "description": "JSON string of filters, e.g. '{\"label\": \"Person\"}' or '{\"entity_id\": \"alice\"}'",
            "nullable": True
        }
    }
    output_type = "string"

    def __init__(self, project_id: str):
        super().__init__()
        self.project_id = project_id

    def forward(self, query_type: str, filters: str = "{}") -> str:
        import supabase_client as db

        try:
            filter_dict = json.loads(filters) if filters else {}
        except json.JSONDecodeError:
            filter_dict = {}

        try:
            if query_type == "entities":
                entities = db.get_entities(self.project_id)
                # Apply label filter
                if "label" in filter_dict:
                    entities = [e for e in entities if e["label"] == filter_dict["label"]]
                # Format for agent
                result = []
                for e in entities:
                    result.append({
                        "entity_id": e["entity_id"],
                        "label": e["label"],
                        "name": e["name"],
                        "properties": e.get("properties", {}),
                        "source_citation": e.get("source_citation", "")
                    })
                return json.dumps(result, indent=2)

            elif query_type == "relationships":
                rels = db.get_relationships(self.project_id)
                # Apply relation_type filter
                if "relation_type" in filter_dict:
                    rels = [r for r in rels if r["relation_type"] == filter_dict["relation_type"]]
                result = []
                for r in rels:
                    result.append({
                        "source": r["source_entity_id"],
                        "target": r["target_entity_id"],
                        "type": r["relation_type"],
                        "evidence": r.get("evidence", "")
                    })
                return json.dumps(result, indent=2)

            elif query_type == "entity_by_id":
                entity_id = filter_dict.get("entity_id", "")
                if not entity_id:
                    return "Error: 'entity_id' filter required for entity_by_id query"
                entity = db.get_entity_by_entity_id(self.project_id, entity_id)
                if entity:
                    return json.dumps(entity, indent=2, default=str)
                return f"Entity '{entity_id}' not found"

            elif query_type == "connected_entities":
                entity_id = filter_dict.get("entity_id", "")
                if not entity_id:
                    return "Error: 'entity_id' filter required for connected_entities query"
                rels = db.get_relationships(self.project_id)
                connected = set()
                for r in rels:
                    if r["source_entity_id"] == entity_id:
                        connected.add(r["target_entity_id"])
                    elif r["target_entity_id"] == entity_id:
                        connected.add(r["source_entity_id"])
                # Fetch entity details
                all_entities = db.get_entities(self.project_id)
                result = [e for e in all_entities if e["entity_id"] in connected]
                return json.dumps([{
                    "entity_id": e["entity_id"],
                    "label": e["label"],
                    "name": e["name"],
                    "properties": e.get("properties", {})
                } for e in result], indent=2)

            else:
                return f"Unknown query_type: {query_type}. Use 'entities', 'relationships', 'entity_by_id', or 'connected_entities'."

        except Exception as e:
            return f"Query error: {str(e)}"


class GraphAnalysisTool(Tool):
    """Tool for computational analysis on the knowledge graph."""
    name = "analyze_graph"
    description = (
        "Perform analytical computations on the knowledge graph. "
        "analysis_type can be: 'entity_count', 'relationship_count', 'most_connected', "
        "'entity_overlap', 'path_between'. "
        "params is a JSON string with analysis-specific parameters."
    )
    inputs = {
        "analysis_type": {
            "type": "string",
            "description": "Type of analysis: 'entity_count', 'relationship_count', 'most_connected', 'entity_overlap', 'path_between'"
        },
        "params": {
            "type": "string",
            "description": "JSON string of parameters, e.g. '{\"label\": \"Person\"}'",
            "nullable": True
        }
    }
    output_type = "string"

    def __init__(self, project_id: str):
        super().__init__()
        self.project_id = project_id

    def forward(self, analysis_type: str, params: str = "{}") -> str:
        import supabase_client as db

        try:
            param_dict = json.loads(params) if params else {}
        except json.JSONDecodeError:
            param_dict = {}

        try:
            entities = db.get_entities(self.project_id)
            relationships = db.get_relationships(self.project_id)

            if analysis_type == "entity_count":
                label = param_dict.get("label")
                if label:
                    count = sum(1 for e in entities if e["label"] == label)
                    return f"Found {count} entities with label '{label}'"
                # Count by label
                counts = {}
                for e in entities:
                    counts[e["label"]] = counts.get(e["label"], 0) + 1
                return json.dumps(counts, indent=2)

            elif analysis_type == "relationship_count":
                counts = {}
                for r in relationships:
                    counts[r["relation_type"]] = counts.get(r["relation_type"], 0) + 1
                return json.dumps(counts, indent=2)

            elif analysis_type == "most_connected":
                # Find entities with most connections
                connection_count = {}
                for r in relationships:
                    connection_count[r["source_entity_id"]] = connection_count.get(r["source_entity_id"], 0) + 1
                    connection_count[r["target_entity_id"]] = connection_count.get(r["target_entity_id"], 0) + 1

                # Sort by connections
                sorted_entities = sorted(connection_count.items(), key=lambda x: x[1], reverse=True)
                top_n = int(param_dict.get("top_n", 5))
                result = []
                entity_map = {e["entity_id"]: e for e in entities}
                for eid, count in sorted_entities[:top_n]:
                    e = entity_map.get(eid, {})
                    result.append({
                        "entity_id": eid,
                        "name": e.get("name", eid),
                        "label": e.get("label", "Unknown"),
                        "connections": count
                    })
                return json.dumps(result, indent=2)

            elif analysis_type == "entity_overlap":
                # Find entities that share connections to the same targets
                label_filter = param_dict.get("label", "Person")
                filtered_entities = [e for e in entities if e["label"] == label_filter]

                # Build adjacency for each entity
                adjacency = {}
                for e in filtered_entities:
                    eid = e["entity_id"]
                    adjacency[eid] = set()
                    for r in relationships:
                        if r["source_entity_id"] == eid:
                            adjacency[eid].add(r["target_entity_id"])
                        elif r["target_entity_id"] == eid:
                            adjacency[eid].add(r["source_entity_id"])

                # Calculate pairwise overlap
                overlaps = []
                eids = list(adjacency.keys())
                for i in range(len(eids)):
                    for j in range(i + 1, len(eids)):
                        shared = adjacency[eids[i]] & adjacency[eids[j]]
                        if shared:
                            total = adjacency[eids[i]] | adjacency[eids[j]]
                            score = len(shared) / len(total) if total else 0
                            e1 = next((e for e in filtered_entities if e["entity_id"] == eids[i]), {})
                            e2 = next((e for e in filtered_entities if e["entity_id"] == eids[j]), {})
                            overlaps.append({
                                "entity_1": e1.get("name", eids[i]),
                                "entity_2": e2.get("name", eids[j]),
                                "overlap_score": round(score, 3),
                                "shared_connections": list(shared)
                            })

                overlaps.sort(key=lambda x: x["overlap_score"], reverse=True)
                return json.dumps(overlaps[:int(param_dict.get("top_n", 5))], indent=2)

            elif analysis_type == "path_between":
                source = param_dict.get("source", "")
                target = param_dict.get("target", "")
                if not source or not target:
                    return "Error: 'source' and 'target' params required"

                # Simple BFS path finding
                adj = {}
                for r in relationships:
                    adj.setdefault(r["source_entity_id"], []).append((r["target_entity_id"], r["relation_type"]))
                    adj.setdefault(r["target_entity_id"], []).append((r["source_entity_id"], r["relation_type"]))

                visited = {source}
                queue = [(source, [(source, "START")])]
                while queue:
                    current, path = queue.pop(0)
                    if current == target:
                        return json.dumps({"path": path, "length": len(path) - 1}, indent=2)
                    for neighbor, rel_type in adj.get(current, []):
                        if neighbor not in visited:
                            visited.add(neighbor)
                            queue.append((neighbor, path + [(neighbor, rel_type)]))

                return f"No path found between '{source}' and '{target}'"

            else:
                return f"Unknown analysis_type: {analysis_type}"

        except Exception as e:
            return f"Analysis error: {str(e)}\n{traceback.format_exc()}"


def create_agent(project_id: str) -> CodeAgent:
    """Create a SmolAgents CodeAgent with graph tools for a specific project."""
    model = get_llm_model()
    tools = [
        GraphQueryTool(project_id),
        GraphAnalysisTool(project_id)
    ]
    agent = CodeAgent(
        tools=tools,
        model=model,
        additional_authorized_imports=["json", "collections", "math", "statistics"],
        max_steps=4
    )
    return agent


def _is_complex_query(query: str) -> bool:
    """Detect if a query needs SmolAgent's computational reasoning."""
    complex_keywords = [
        "overlap", "centrality", "most connected", "path between",
        "calculate", "compute", "compare", "rank", "top ",
        "highest", "lowest", "average", "correlation",
        "cross-departmental", "how many connections"
    ]
    q = query.lower()
    return any(kw in q for kw in complex_keywords)


def run_query(project_id: str, user_query: str) -> dict:
    """
    Run a user query against the knowledge graph.
    Uses direct LLM for simple queries (fast, 1 API call).
    Uses SmolAgent only for complex analytical queries.
    """
    if _is_complex_query(user_query):
        return _smolagent_query(project_id, user_query)
    else:
        return _direct_query(project_id, user_query)


def _direct_query(project_id: str, user_query: str) -> dict:
    """Fast path: direct Groq LLM call with full graph context (1 API call)."""
    import supabase_client as db
    from groq import Groq

    entities = db.get_entities(project_id)
    relationships = db.get_relationships(project_id)

    # Build rich context
    entity_lines = []
    for e in entities[:60]:
        props = ", ".join(f"{k}={v}" for k, v in e.get("properties", {}).items()) if e.get("properties") else ""
        entity_lines.append(
            f"- [{e['label']}] {e['name']} (id: {e['entity_id']}){' | ' + props if props else ''} — source: \"{e.get('source_citation', '')}\""
        )

    rel_lines = []
    for r in relationships[:60]:
        rel_lines.append(
            f"- {r['source_entity_id']} --[{r['relation_type']}]--> {r['target_entity_id']} — evidence: \"{r.get('evidence', '')}\""
        )

    context = f"""Knowledge Graph ({len(entities)} entities, {len(relationships)} relationships):

ENTITIES:
{chr(10).join(entity_lines) if entity_lines else "No entities yet."}

RELATIONSHIPS:
{chr(10).join(rel_lines) if rel_lines else "No relationships yet."}"""

    api_key = os.getenv("GROQ_API_KEY")
    client = Groq(api_key=api_key)
    model_name = os.getenv("LLM_MODEL", "groq/llama-3.3-70b-versatile").replace("groq/", "")

    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are KNOT, an analytical Knowledge Graph assistant. "
                    "Answer questions based ONLY on the graph data provided. "
                    "Cite specific entity names and relationships as evidence. "
                    "Be concise but thorough. If the data doesn't contain the answer, say so."
                )
            },
            {"role": "user", "content": f"{context}\n\nQuestion: {user_query}"}
        ],
        temperature=0.2,
        max_tokens=2048
    )

    answer = response.choices[0].message.content.strip()

    # Extract grounding nodes
    grounding = set()
    for e in entities:
        if e["name"].lower() in answer.lower() or e["entity_id"] in answer.lower():
            grounding.add(e["entity_id"])

    code = f"# Direct LLM query with graph context\n# {len(entities)} entities, {len(relationships)} relationships analyzed"

    return {
        "answer": answer,
        "code_executed": code,
        "grounding_nodes": list(grounding)
    }


def _smolagent_query(project_id: str, user_query: str) -> dict:
    """Complex path: SmolAgent CodeAgent for computational reasoning."""
    try:
        agent = create_agent(project_id)

        prompt = f"""You are an analytical agent for a Knowledge Graph system called KNOT.
You have access to two tools:
1. query_knowledge_graph - to fetch entities and relationships (returns JSON STRING, use json.loads() to parse)
2. analyze_graph - to perform computations like most_connected, entity_overlap, path_between

User Query: {user_query}

IMPORTANT RULES:
- Tool outputs are JSON strings. ALWAYS use json.loads() to convert them to Python objects before iterating.
- Do NOT import external libraries. Only use: json, collections, math, statistics, re, itertools.
- For graph analysis, prefer the analyze_graph tool.
- Call final_answer() with your answer."""

        result = agent.run(prompt)

        # Extract code from agent logs
        code_parts = []
        grounding = set()

        if hasattr(agent, 'logs') and agent.logs:
            for log in agent.logs:
                if hasattr(log, 'tool_calls') and log.tool_calls:
                    for tc in log.tool_calls:
                        code_parts.append(f"# Tool: {tc.name}")
                        if hasattr(tc, 'arguments'):
                            for k, v in tc.arguments.items():
                                code_parts.append(f"#   {k}: {v}")

        answer = str(result) if result else "I wasn't able to find an answer based on the current graph data."

        import supabase_client as db
        entities = db.get_entities(project_id)
        for e in entities:
            if e["name"].lower() in answer.lower() or e["entity_id"] in answer.lower():
                grounding.add(e["entity_id"])

        code_executed = "\n".join(code_parts) if code_parts else "# SmolAgent reasoning"

        return {
            "answer": answer,
            "code_executed": code_executed,
            "grounding_nodes": list(grounding)
        }

    except Exception as e:
        # Fall back to direct query
        return _direct_query(project_id, user_query)


def _fallback_query(project_id: str, user_query: str, error: str = "") -> dict:
    """Fallback: use direct Groq LLM call with graph context if SmolAgent fails."""
    import supabase_client as db
    from groq import Groq

    entities = db.get_entities(project_id)
    relationships = db.get_relationships(project_id)

    # Build context
    entity_desc = "\n".join([
        f"- {e['name']} ({e['label']}): {e.get('source_citation', '')}"
        for e in entities[:50]
    ])
    rel_desc = "\n".join([
        f"- {r['source_entity_id']} --[{r['relation_type']}]--> {r['target_entity_id']}: {r.get('evidence', '')}"
        for r in relationships[:50]
    ])

    context = f"""Knowledge Graph Data:

ENTITIES:
{entity_desc if entity_desc else "No entities found."}

RELATIONSHIPS:
{rel_desc if rel_desc else "No relationships found."}
"""

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY must be set in .env")
    client = Groq(api_key=api_key)
    model_name = os.getenv("LLM_MODEL", "groq/llama-3.3-70b-versatile").replace("groq/", "")

    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "You are an analytical assistant for a Knowledge Graph. Answer questions based ONLY on the provided graph data. Cite specific entities and relationships as evidence."},
            {"role": "user", "content": f"Graph Data:\n{context}\n\nQuestion: {user_query}"}
        ],
        temperature=0.2,
        max_tokens=2048
    )

    answer = response.choices[0].message.content.strip()

    # Extract grounding
    grounding = set()
    for e in entities:
        if e["name"].lower() in answer.lower() or e["entity_id"] in answer.lower():
            grounding.add(e["entity_id"])

    code = f"# Fallback: Direct LLM query with graph context\n# SmolAgent error: {error}\n# Used {len(entities)} entities and {len(relationships)} relationships as context"

    return {
        "answer": answer,
        "code_executed": code,
        "grounding_nodes": list(grounding)
    }
