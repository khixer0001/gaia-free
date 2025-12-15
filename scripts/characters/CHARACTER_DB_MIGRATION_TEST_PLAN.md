# Character Database Migration - Manual Test Plan

This document outlines how to manually test the character-to-database migration implementation.

## Prerequisites

1. **Database Setup**
   - Ensure PostgreSQL is running
   - Run all migrations including `21-add-scene-entity-character-fk.sql`
   ```bash
   # From backend container
   cd /app && python3 gaia.py migrate
   ```

2. **Feature Flag**
   - `USE_CHARACTER_DATABASE=true` (default) enables DB storage
   - Set to `false` to test disk-only mode

## Test Scenarios

### 1. New Campaign with DB Enabled (Primary Path)

**Test Steps:**
1. Start with `USE_CHARACTER_DATABASE=true` (default)
2. Create a new campaign via UI or API
3. Create a character in the campaign
4. Verify character appears in database

**Verification:**
```sql
-- Check character_profiles table
SELECT character_id, external_character_id, name, character_class, level
FROM game.character_profiles
ORDER BY created_at DESC LIMIT 5;

-- Check campaign_instances table
SELECT ci.instance_id, cp.name, ci.campaign_id, ci.hit_points_current
FROM game.character_campaign_instances ci
JOIN game.character_profiles cp ON cp.character_id = ci.character_id
ORDER BY ci.created_at DESC LIMIT 5;
```

**Expected:**
- Character profile exists in `game.character_profiles`
- Campaign instance exists in `game.character_campaign_instances` if campaign_uuid was provided
- Character JSON also saved to disk as backup

### 2. Arena Quick Start

**Test Steps:**
1. Use the Arena Quick Start feature
2. This creates 2 player characters and 2 hostile NPCs

**Verification:**
```sql
-- Check character profiles (should have 4 for arena)
SELECT external_character_id, name, character_type
FROM game.character_profiles
WHERE name LIKE '%Arena%' OR name LIKE '%Gladiator%' OR name LIKE '%Champion%'
ORDER BY created_at DESC;

-- Check for hostile NPCs in npc_profiles (if migration run)
SELECT npc_id, external_npc_id, display_name, tags
FROM game.npc_profiles
WHERE 'hostile' = ANY(tags)
ORDER BY created_at DESC;
```

**Expected:**
- All 4 combatants have character profiles
- Scene entities reference character_db_id

### 3. Legacy Migration (Disk to DB)

**Test Steps:**
1. Start with `USE_CHARACTER_DATABASE=false`
2. Create a campaign and character
3. Stop the application
4. Set `USE_CHARACTER_DATABASE=true`
5. Start the application
6. Load the campaign/character

**Verification:**
```sql
-- Before migration (should be empty)
SELECT * FROM game.character_profiles WHERE external_character_id = 'your_char_id';

-- After loading (should exist)
SELECT * FROM game.character_profiles WHERE external_character_id = 'your_char_id';
```

**Expected:**
- Loading a disk-only character triggers eager migration to DB
- Character now exists in both disk and DB

### 4. Bulk Migration Script

**Test Steps:**
```bash
# From backend container
cd /app/scripts/characters
python3 migrate_characters_to_db.py --dry-run
python3 migrate_characters_to_db.py
```

**Verification:**
- Review the migration output for any errors
- Check database counts before and after

### 5. Scene-Character FK Integration

**Test Steps:**
1. Create a campaign with characters
2. Start a scene with those characters
3. Verify scene_entities have character_db_id populated

**Verification:**
```sql
SELECT se.scene_id, se.entity_id, se.entity_type, se.character_db_id, cp.name
FROM game.scene_entities se
LEFT JOIN game.character_profiles cp ON cp.character_id = se.character_db_id
WHERE se.entity_type = 'character'
ORDER BY se.joined_at DESC;
```

**Expected:**
- `character_db_id` is populated for character-type entities
- FK relationship is valid (join returns character name)

### 6. Database Failure Fallback

**Test Steps:**
1. Start with `USE_CHARACTER_DATABASE=true`
2. Create a campaign and character (should save to both DB and disk)
3. Stop the database (or simulate DB error)
4. Try to load the character

**Expected:**
- Character loads from disk fallback
- Application logs warning about DB failure but continues

### 7. Feature Flag Toggle

**Test Steps:**
1. Test with `USE_CHARACTER_DATABASE=true`: verify DB writes
2. Test with `USE_CHARACTER_DATABASE=false`: verify disk-only
3. Test with `USE_CHARACTER_DATABASE=TRUE` (uppercase): should work (case-insensitive)

**Verification:**
- Check logs for "CharacterStorageAdapter initialized with database support" vs "disk-only mode"

## API Endpoints to Test

| Endpoint | Method | Expected Behavior |
|----------|--------|-------------------|
| `/api/campaigns/{id}/initialize` | POST | Creates characters in DB |
| `/api/campaigns/arena/quick-start` | POST | Creates arena combatants in DB |
| `/api/characters/{id}/portrait/generate` | POST | Loads character (triggers migration if legacy) |
| `/api/campaigns/{id}/start-from-seats` | POST | Loads seat characters (triggers migration if legacy) |

## Database Tables to Verify

| Table | Purpose |
|-------|---------|
| `game.character_profiles` | Core character data |
| `game.character_campaign_instances` | Per-campaign character state |
| `game.npc_profiles` | Lightweight NPC records |
| `game.scene_entities` | Scene participants with `character_db_id` FK |
| `game.campaigns` | Campaign metadata |

## Automated Tests

Run the test suite to verify:
```bash
# From backend container
python3 gaia.py test backend/test/storage/test_character_storage_adapter.py -v
```

Expected: All tests pass (1 skipped for NPC profile until migration runs)

## Rollback Plan

If issues occur:
1. Set `USE_CHARACTER_DATABASE=false`
2. Characters will load from disk-only
3. DB records remain but won't be used

## Known Limitations

1. **NPC Profile FK**: The `npc_profiles.character_profile_id` column requires running migration 21
2. **Eager Migration Context**: Legacy characters migrated during load may lack user_id/user_email context
3. **Scene Entity FK**: Only populated for characters created after this migration
