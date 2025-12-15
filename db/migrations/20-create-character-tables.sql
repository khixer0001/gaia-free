-- Character Profile Tables Migration
-- Creates tables for character storage in PostgreSQL

-- Character Profiles: Global character identity (shared across campaigns)
CREATE TABLE IF NOT EXISTS game.character_profiles (
    character_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_character_id VARCHAR(255) NOT NULL UNIQUE,

    -- Core identity
    name VARCHAR(255) NOT NULL,
    character_type VARCHAR(50) NOT NULL DEFAULT 'npc',
    race VARCHAR(100) NOT NULL DEFAULT 'human',
    character_class VARCHAR(100) NOT NULL DEFAULT 'adventurer',
    base_level INTEGER NOT NULL DEFAULT 1,

    -- Voice assignment
    voice_id VARCHAR(255),
    voice_settings JSONB DEFAULT '{}',
    voice_archetype VARCHAR(50),

    -- Visual representation
    portrait_url VARCHAR(1000),
    portrait_path VARCHAR(1000),
    portrait_prompt TEXT,
    additional_images JSONB DEFAULT '[]',

    -- Visual metadata
    gender VARCHAR(50),
    age_category VARCHAR(50),
    build VARCHAR(50),
    height_description VARCHAR(255),
    facial_expression TEXT,
    facial_features TEXT,
    attire TEXT,
    primary_weapon TEXT,
    distinguishing_feature TEXT,
    background_setting TEXT,
    pose TEXT,

    -- Descriptions
    backstory TEXT DEFAULT '',
    description TEXT DEFAULT '',
    appearance TEXT DEFAULT '',
    visual_description TEXT DEFAULT '',

    -- Personality (JSONB arrays)
    personality_traits JSONB DEFAULT '[]',
    bonds JSONB DEFAULT '[]',
    flaws JSONB DEFAULT '[]',

    -- Ability scores
    strength INTEGER NOT NULL DEFAULT 10,
    dexterity INTEGER NOT NULL DEFAULT 10,
    constitution INTEGER NOT NULL DEFAULT 10,
    intelligence INTEGER NOT NULL DEFAULT 10,
    wisdom INTEGER NOT NULL DEFAULT 10,
    charisma INTEGER NOT NULL DEFAULT 10,

    -- Metadata
    total_interactions INTEGER NOT NULL DEFAULT 0,

    -- Ownership
    created_by_user_id VARCHAR(255),
    created_by_email VARCHAR(255),

    -- Soft delete
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,

    -- Timestamps (from BaseModel)
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for character_profiles
CREATE INDEX IF NOT EXISTS idx_character_profiles_external_id ON game.character_profiles(external_character_id);
CREATE INDEX IF NOT EXISTS idx_character_profiles_name ON game.character_profiles(name);
CREATE INDEX IF NOT EXISTS idx_character_profiles_created_by ON game.character_profiles(created_by_user_id);
CREATE INDEX IF NOT EXISTS idx_character_profiles_is_deleted ON game.character_profiles(is_deleted);


-- Character Campaign Instances: Campaign-specific state
CREATE TABLE IF NOT EXISTS game.character_campaign_instances (
    instance_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    character_id UUID NOT NULL REFERENCES game.character_profiles(character_id) ON DELETE CASCADE,
    campaign_id UUID NOT NULL REFERENCES game.campaigns(campaign_id) ON DELETE CASCADE,

    -- Campaign-specific state
    current_level INTEGER NOT NULL,
    hit_points_current INTEGER NOT NULL,
    hit_points_max INTEGER NOT NULL,
    armor_class INTEGER NOT NULL,

    -- Status
    status VARCHAR(50) NOT NULL DEFAULT 'healthy',
    status_effects JSONB NOT NULL DEFAULT '[]',

    -- Inventory and abilities
    inventory JSONB NOT NULL DEFAULT '{}',
    abilities JSONB NOT NULL DEFAULT '{}',

    -- Quests and location
    quests JSONB NOT NULL DEFAULT '[]',
    location VARCHAR(500),

    -- Dialog history
    dialog_history JSONB NOT NULL DEFAULT '[]',

    -- Role and capabilities
    character_role VARCHAR(50) NOT NULL DEFAULT 'player',
    capabilities INTEGER NOT NULL DEFAULT 0,

    -- Combat fields
    action_points JSONB,
    combat_stats JSONB,
    initiative_modifier INTEGER NOT NULL DEFAULT 0,
    hostile BOOLEAN,

    -- Tracking
    first_appearance TIMESTAMPTZ,
    last_interaction TIMESTAMPTZ,
    interaction_count INTEGER NOT NULL DEFAULT 0,

    -- Soft delete
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Unique constraint
    CONSTRAINT uq_character_campaign UNIQUE (character_id, campaign_id)
);

-- Indexes for character_campaign_instances
CREATE INDEX IF NOT EXISTS idx_character_instances_character ON game.character_campaign_instances(character_id);
CREATE INDEX IF NOT EXISTS idx_character_instances_campaign ON game.character_campaign_instances(campaign_id);
CREATE INDEX IF NOT EXISTS idx_character_instances_status ON game.character_campaign_instances(status);
CREATE INDEX IF NOT EXISTS idx_character_instances_is_deleted ON game.character_campaign_instances(is_deleted);


-- NPC Profiles: Lightweight NPC records
CREATE TABLE IF NOT EXISTS game.npc_profiles (
    npc_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_npc_id VARCHAR(255) NOT NULL UNIQUE,

    -- Core identity
    display_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'npc_support',
    description TEXT,

    -- Classification
    tags JSONB DEFAULT '[]',
    relationships JSONB DEFAULT '{}',
    notes JSONB DEFAULT '[]',

    -- Capabilities
    capabilities INTEGER NOT NULL DEFAULT 0,
    has_full_sheet BOOLEAN NOT NULL DEFAULT FALSE,

    -- Optional link to full character profile
    character_profile_id UUID REFERENCES game.character_profiles(character_id) ON DELETE SET NULL,

    -- Campaign association
    campaign_id UUID REFERENCES game.campaigns(campaign_id) ON DELETE CASCADE,

    -- Ownership
    created_by_user_id VARCHAR(255) NOT NULL,
    created_by_email VARCHAR(255),

    -- Soft delete
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for npc_profiles
CREATE INDEX IF NOT EXISTS idx_npc_profiles_external_id ON game.npc_profiles(external_npc_id);
CREATE INDEX IF NOT EXISTS idx_npc_profiles_display_name ON game.npc_profiles(display_name);
CREATE INDEX IF NOT EXISTS idx_npc_profiles_campaign ON game.npc_profiles(campaign_id);
CREATE INDEX IF NOT EXISTS idx_npc_profiles_created_by ON game.npc_profiles(created_by_user_id);
CREATE INDEX IF NOT EXISTS idx_npc_profiles_is_deleted ON game.npc_profiles(is_deleted);


-- Character Users: Ownership and sharing associations
CREATE TABLE IF NOT EXISTS game.character_users (
    association_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    character_id UUID NOT NULL REFERENCES game.character_profiles(character_id) ON DELETE CASCADE,

    -- User info
    user_id VARCHAR(255) NOT NULL,
    user_email VARCHAR(255),

    -- Access role (owner, editor, viewer)
    role VARCHAR(50) NOT NULL DEFAULT 'owner',

    -- Tracking
    granted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    granted_by_user_id VARCHAR(255),

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Unique constraint
    CONSTRAINT uq_character_user UNIQUE (character_id, user_id)
);

-- Indexes for character_users
CREATE INDEX IF NOT EXISTS idx_character_users_character ON game.character_users(character_id);
CREATE INDEX IF NOT EXISTS idx_character_users_user ON game.character_users(user_id);
CREATE INDEX IF NOT EXISTS idx_character_users_role ON game.character_users(role);


-- Update triggers for updated_at
CREATE OR REPLACE FUNCTION game.update_character_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_character_profiles_updated_at ON game.character_profiles;
CREATE TRIGGER trg_character_profiles_updated_at
    BEFORE UPDATE ON game.character_profiles
    FOR EACH ROW
    EXECUTE FUNCTION game.update_character_updated_at();

DROP TRIGGER IF EXISTS trg_character_instances_updated_at ON game.character_campaign_instances;
CREATE TRIGGER trg_character_instances_updated_at
    BEFORE UPDATE ON game.character_campaign_instances
    FOR EACH ROW
    EXECUTE FUNCTION game.update_character_updated_at();

DROP TRIGGER IF EXISTS trg_npc_profiles_updated_at ON game.npc_profiles;
CREATE TRIGGER trg_npc_profiles_updated_at
    BEFORE UPDATE ON game.npc_profiles
    FOR EACH ROW
    EXECUTE FUNCTION game.update_character_updated_at();

DROP TRIGGER IF EXISTS trg_character_users_updated_at ON game.character_users;
CREATE TRIGGER trg_character_users_updated_at
    BEFORE UPDATE ON game.character_users
    FOR EACH ROW
    EXECUTE FUNCTION game.update_character_updated_at();


-- Add character_db_id FK to scene_entities table
-- Allows optional linking of scene entities to character profiles for referential integrity
ALTER TABLE game.scene_entities
ADD COLUMN IF NOT EXISTS character_db_id UUID
REFERENCES game.character_profiles(character_id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_scene_entities_character_db_id
ON game.scene_entities(character_db_id) WHERE character_db_id IS NOT NULL;

COMMENT ON COLUMN game.scene_entities.character_db_id IS
'Optional FK to character_profiles for character-type entities. NULL for non-character entities or legacy records.';
