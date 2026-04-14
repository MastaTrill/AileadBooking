-- Supabase Migration: Create tables for AileadBooking
-- Run this in Supabase SQL Editor first, then run migrate_to_supabase.py

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    password TEXT NOT NULL,
    client_id INTEGER NOT NULL DEFAULT 0,
    email TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT 'client'
);

-- Leads table
CREATE TABLE IF NOT EXISTS leads (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    zip TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '',
    last_msg TEXT NOT NULL DEFAULT '',
    ai_notes TEXT NOT NULL DEFAULT '',
    client_id INTEGER NOT NULL DEFAULT 0
);

-- Followups table
CREATE TABLE IF NOT EXISTS followups (
    id SERIAL PRIMARY KEY,
    lead_id INTEGER NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    due_time TEXT NOT NULL DEFAULT '',
    sent INTEGER NOT NULL DEFAULT 0
);

-- Sessions table
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    username TEXT,
    client_id INTEGER,
    role TEXT,
    created_at TEXT,
    last_active TEXT
);

-- Lead notes table
CREATE TABLE IF NOT EXISTS lead_notes (
    id SERIAL PRIMARY KEY,
    lead_id INTEGER NOT NULL,
    note TEXT,
    created_at TEXT,
    created_by TEXT
);

-- Lead tags table
CREATE TABLE IF NOT EXISTS lead_tags (
    lead_id INTEGER NOT NULL,
    tag TEXT NOT NULL,
    PRIMARY KEY (lead_id, tag)
);

-- Appointments table
CREATE TABLE IF NOT EXISTS appointments (
    id SERIAL PRIMARY KEY,
    lead_id INTEGER NOT NULL,
    client_id INTEGER,
    event_id TEXT NOT NULL DEFAULT '',
    title TEXT,
    description TEXT NOT NULL DEFAULT '',
    start_time TEXT,
    end_time TEXT,
    timezone TEXT,
    status TEXT DEFAULT 'scheduled'
);

-- Webchat sessions table
CREATE TABLE IF NOT EXISTS webchat_sessions (
    session_id TEXT PRIMARY KEY,
    client_id INTEGER,
    user_id TEXT,
    created_at TEXT
);

-- Webchat messages table
CREATE TABLE IF NOT EXISTS webchat_messages (
    id SERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    sender TEXT,
    message TEXT,
    created_at TEXT
);

-- Enable RLS
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE followups ENABLE ROW LEVEL SECURITY;
ALTER TABLE sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE lead_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE lead_tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE webchat_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE webchat_messages ENABLE ROW LEVEL SECURITY;

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_leads_client_id ON leads(client_id);
CREATE INDEX IF NOT EXISTS idx_followups_lead_id ON followups(lead_id);
CREATE INDEX IF NOT EXISTS idx_followups_sent ON followups(sent);
CREATE INDEX IF NOT EXISTS idx_sessions_session_id ON sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_lead_notes_lead_id ON lead_notes(lead_id);
CREATE INDEX IF NOT EXISTS idx_appointments_lead_id ON appointments(lead_id);
CREATE INDEX IF NOT EXISTS idx_appointments_client_id ON appointments(client_id);
CREATE INDEX IF NOT EXISTS idx_webchat_sessions_session_id ON webchat_sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_webchat_messages_session_id ON webchat_messages(session_id);