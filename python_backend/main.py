"""
KNOT – Knowledge Network & Ontology Tracker
FastAPI Backend with real integrations:
- PydanticAI extraction (via Groq LLM)
- SmolAgents CodeAgent for graph reasoning
- Supabase for persistence
- File upload + parsing
"""
import os
import sys
import json
from typing import List
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware

# Load env before any imports that need it
load_dotenv()

from schemas import (
    ProjectCreate, ProjectResponse, 
    QueryRequest, QueryResponse,
    MessageResponse, UploadResponse, GraphData
)
import supabase_client as db
import file_parser
import extraction
import graph_agent

app = FastAPI(
    title="KNOT – Knowledge Network & Ontology Tracker",
    description="AI-powered knowledge graph extraction and reasoning",
    version="1.0.0"
)

# CORS - allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Health Check
# ============================================================
@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "knot-backend"}


# ============================================================
# Projects CRUD
# ============================================================
@app.get("/api/projects", response_model=List[ProjectResponse])
async def list_projects():
    """List all projects."""
    try:
        projects = db.list_projects()
        return [ProjectResponse(
            id=str(p["id"]),
            name=p["name"],
            description=p.get("description", ""),
            created_at=str(p["created_at"])
        ) for p in projects]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects", response_model=ProjectResponse)
async def create_project(body: ProjectCreate):
    """Create a new project."""
    try:
        p = db.create_project(body.name, body.description)
        return ProjectResponse(
            id=str(p["id"]),
            name=p["name"],
            description=p.get("description", ""),
            created_at=str(p["created_at"])
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    """Delete a project and all its data."""
    try:
        db.delete_project(project_id)
        return {"status": "deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# File Upload & Extraction
# ============================================================
@app.post("/api/projects/{project_id}/upload", response_model=UploadResponse)
async def upload_file(project_id: str, file: UploadFile = File(...)):
    """Upload a file, extract entities/relationships, and seed the graph."""
    try:
        # Verify project exists
        project = db.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # Read and parse file
        content = await file.read()
        text, file_type = file_parser.parse_file(content, file.filename or "unknown.txt")

        if not text or len(text.strip()) < 10:
            raise HTTPException(status_code=400, detail="File contains no extractable text")

        # Store document
        doc = db.create_document(project_id, file.filename or "unknown", text, file_type)

        # Extract entities and relationships using PydanticAI
        result = extraction.extract_entities_and_relationships(text)

        # Store in Supabase
        if result.entities:
            entity_dicts = [e.model_dump() for e in result.entities]
            # Convert enum to string for storage
            for ed in entity_dicts:
                ed["label"] = ed["label"].value if hasattr(ed["label"], "value") else str(ed["label"])
            db.create_entities(project_id, doc["id"], entity_dicts)

        if result.relationships:
            rel_dicts = [r.model_dump() for r in result.relationships]
            db.create_relationships(project_id, rel_dicts)

        # Get updated graph data
        graph = db.get_graph_data(project_id)

        # Save extraction message to conversation
        msg_content = f"📄 **Uploaded: {file.filename}**\n\n{result.summary}\n\nExtracted **{len(result.entities)} entities** and **{len(result.relationships)} relationships**."
        db.create_message(
            project_id, "agent", msg_content,
            grounding=[e.entity_id for e in result.entities]
        )

        return UploadResponse(
            document_id=str(doc["id"]),
            filename=file.filename or "unknown",
            entities_extracted=len(result.entities),
            relationships_extracted=len(result.relationships),
            summary=result.summary,
            graph_data=GraphData(**graph)
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


# ============================================================
# Chat / Query
# ============================================================
@app.post("/api/projects/{project_id}/query", response_model=QueryResponse)
async def query_graph(project_id: str, body: QueryRequest):
    """Query the knowledge graph using SmolAgent reasoning."""
    try:
        # Verify project exists
        project = db.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # Save user message
        db.create_message(project_id, "user", body.query)

        # Run through SmolAgent
        result = graph_agent.run_query(project_id, body.query)

        # Save agent response
        db.create_message(
            project_id, "agent",
            result["answer"],
            code=result.get("code_executed", ""),
            grounding=result.get("grounding_nodes", [])
        )

        return QueryResponse(
            answer=result["answer"],
            code_executed=result.get("code_executed", ""),
            grounding_nodes=result.get("grounding_nodes", [])
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


# ============================================================
# Messages (Conversation History)
# ============================================================
@app.get("/api/projects/{project_id}/messages", response_model=List[MessageResponse])
async def get_messages(project_id: str):
    """Get conversation history for a project."""
    try:
        messages = db.get_messages(project_id)
        return [MessageResponse(
            id=str(m["id"]),
            project_id=str(m["project_id"]),
            role=m["role"],
            content=m["content"],
            code=m.get("code", ""),
            grounding=m.get("grounding", []),
            created_at=str(m["created_at"])
        ) for m in messages]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# Graph Data (for visualization)
# ============================================================
@app.get("/api/projects/{project_id}/graph")
async def get_graph(project_id: str):
    """Get graph visualization data (nodes + edges) for a project."""
    try:
        project = db.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        graph = db.get_graph_data(project_id)
        return graph
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# Main
# ============================================================
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    print(f"\n🔗 KNOT Backend starting on http://localhost:{port}")
    print(f"📡 API docs at http://localhost:{port}/docs\n")
    uvicorn.run(app, host="0.0.0.0", port=port)
