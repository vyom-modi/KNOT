"""
Supabase client and database helper functions for KNOT.
"""
import os
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

_client: Optional[Client] = None


def get_client() -> Client:
    """Get or create the Supabase client singleton."""
    global _client
    if _client is None:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_KEY")
        if not url or not key:
            raise ValueError("SUPABASE_URL and SUPABASE_KEY must be set in .env")
        _client = create_client(url, key)
    return _client


# --- Projects ---

def create_project(name: str, description: str = "") -> Dict[str, Any]:
    client = get_client()
    result = client.table("projects").insert({
        "name": name,
        "description": description
    }).execute()
    return result.data[0]


def list_projects() -> List[Dict[str, Any]]:
    client = get_client()
    result = client.table("projects").select("*").order("created_at", desc=True).execute()
    return result.data


def get_project(project_id: str) -> Optional[Dict[str, Any]]:
    client = get_client()
    result = client.table("projects").select("*").eq("id", project_id).execute()
    return result.data[0] if result.data else None


def delete_project(project_id: str) -> bool:
    client = get_client()
    client.table("projects").delete().eq("id", project_id).execute()
    return True


# --- Documents ---

def create_document(project_id: str, filename: str, content_text: str, file_type: str) -> Dict[str, Any]:
    client = get_client()
    result = client.table("documents").insert({
        "project_id": project_id,
        "filename": filename,
        "content_text": content_text,
        "file_type": file_type
    }).execute()
    return result.data[0]


def get_documents(project_id: str) -> List[Dict[str, Any]]:
    client = get_client()
    result = client.table("documents").select("*").eq("project_id", project_id).order("created_at").execute()
    return result.data


# --- Entities ---

def create_entities(project_id: str, document_id: str, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not entities:
        return []
    client = get_client()
    rows = []
    for e in entities:
        rows.append({
            "project_id": project_id,
            "document_id": document_id,
            "entity_id": e["entity_id"],
            "label": e["label"],
            "name": e["name"],
            "source_citation": e.get("source_citation", ""),
            "properties": e.get("properties", {})
        })
    result = client.table("entities").insert(rows).execute()
    return result.data


def get_entities(project_id: str) -> List[Dict[str, Any]]:
    client = get_client()
    result = client.table("entities").select("*").eq("project_id", project_id).execute()
    return result.data


def get_entity_by_entity_id(project_id: str, entity_id: str) -> Optional[Dict[str, Any]]:
    client = get_client()
    result = (client.table("entities")
              .select("*")
              .eq("project_id", project_id)
              .eq("entity_id", entity_id)
              .execute())
    return result.data[0] if result.data else None


# --- Relationships ---

def create_relationships(project_id: str, relationships: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not relationships:
        return []
    client = get_client()
    rows = []
    for r in relationships:
        rows.append({
            "project_id": project_id,
            "source_entity_id": r["source_entity_id"],
            "target_entity_id": r["target_entity_id"],
            "relation_type": r["relation_type"],
            "evidence": r.get("evidence", ""),
            "properties": r.get("properties", {})
        })
    result = client.table("relationships").insert(rows).execute()
    return result.data


def get_relationships(project_id: str) -> List[Dict[str, Any]]:
    client = get_client()
    result = client.table("relationships").select("*").eq("project_id", project_id).execute()
    return result.data


# --- Messages ---

def create_message(project_id: str, role: str, content: str, code: str = "", grounding: List[str] = None) -> Dict[str, Any]:
    client = get_client()
    result = client.table("messages").insert({
        "project_id": project_id,
        "role": role,
        "content": content,
        "code": code,
        "grounding": grounding or []
    }).execute()
    return result.data[0]


def get_messages(project_id: str) -> List[Dict[str, Any]]:
    client = get_client()
    result = client.table("messages").select("*").eq("project_id", project_id).order("created_at").execute()
    return result.data


# --- Graph Data (for visualization) ---

def get_graph_data(project_id: str) -> Dict[str, Any]:
    """Build graph visualization data from entities and relationships."""
    entities = get_entities(project_id)
    relationships = get_relationships(project_id)

    label_group_map = {
        "Person": 2, "Company": 1, "Project": 1,
        "Technology": 3, "Skill": 3, "Location": 5,
        "Department": 4, "Date": 6, "Event": 4,
        "Document": 3, "Issue": 4, "Other": 6
    }

    nodes = []
    seen_ids = set()
    for e in entities:
        eid = e["entity_id"]
        if eid not in seen_ids:
            seen_ids.add(eid)
            nodes.append({
                "id": eid,
                "group": label_group_map.get(e["label"], 6),
                "label": f"{e['name']} ({e['label']})",
                "val": 10
            })

    links = []
    for r in relationships:
        # Only add link if both source and target exist
        if r["source_entity_id"] in seen_ids and r["target_entity_id"] in seen_ids:
            links.append({
                "source": r["source_entity_id"],
                "target": r["target_entity_id"],
                "label": r["relation_type"]
            })

    return {"nodes": nodes, "links": links}
