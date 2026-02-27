"""
Supabase table creation script for KNOT.
Run once: source .venv/bin/activate && python create_tables.py
"""
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")
supabase = create_client(url, key)

# We use Supabase's REST API to execute raw SQL via the rpc endpoint.
# However, the simplest way is to use the Supabase Dashboard SQL editor.
# This script will attempt table creation via postgrest.

SQL = """
-- Projects table
CREATE TABLE IF NOT EXISTS projects (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Documents table
CREATE TABLE IF NOT EXISTS documents (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    content_text TEXT DEFAULT '',
    file_type TEXT DEFAULT 'text',
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Entities table
CREATE TABLE IF NOT EXISTS entities (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
    document_id UUID REFERENCES documents(id) ON DELETE SET NULL,
    entity_id TEXT NOT NULL,
    label TEXT NOT NULL,
    name TEXT NOT NULL,
    source_citation TEXT DEFAULT '',
    properties JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Relationships table 
CREATE TABLE IF NOT EXISTS relationships (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
    source_entity_id TEXT NOT NULL,
    target_entity_id TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    evidence TEXT DEFAULT '',
    properties JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Messages table
CREATE TABLE IF NOT EXISTS messages (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'agent')),
    content TEXT NOT NULL,
    code TEXT DEFAULT '',
    grounding JSONB DEFAULT '[]',
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_entities_project ON entities(project_id);
CREATE INDEX IF NOT EXISTS idx_relationships_project ON relationships(project_id);
CREATE INDEX IF NOT EXISTS idx_messages_project ON messages(project_id);
CREATE INDEX IF NOT EXISTS idx_documents_project ON documents(project_id);
CREATE INDEX IF NOT EXISTS idx_entities_entity_id ON entities(entity_id);
"""

print("=" * 60)
print("KNOT - Supabase Table Creation SQL")
print("=" * 60)
print()
print("Please run the following SQL in your Supabase Dashboard:")
print("  1. Go to https://supabase.com/dashboard")
print("  2. Open your project")  
print("  3. Click 'SQL Editor' in the sidebar")
print("  4. Paste and run the SQL below:")
print()
print(SQL)
print()
print("=" * 60)

# Also write to a file for convenience
with open("create_tables.sql", "w") as f:
    f.write(SQL)
print(f"SQL also saved to: create_tables.sql")
