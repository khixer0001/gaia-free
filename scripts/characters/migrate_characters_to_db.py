#!/usr/bin/env python3
"""
Character Storage Migration Script

Migrates character data from disk-based JSON storage to PostgreSQL database.
Supports both character profiles and campaign instances.

Usage:
    # Dry run (preview changes without applying)
    python scripts/characters/migrate_characters_to_db.py --dry-run

    # Migrate system characters
    python scripts/characters/migrate_characters_to_db.py --user-id system

    # Migrate specific user's characters
    python scripts/characters/migrate_characters_to_db.py --user-id user_abc123 --email user@example.com

    # Migrate with verbose logging
    python scripts/characters/migrate_characters_to_db.py --user-id system --verbose

    # Migrate NPCs for a specific campaign
    python scripts/characters/migrate_characters_to_db.py --npcs-only --campaign-id campaign_123 --user-id dm_user_id
"""

import argparse
import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime


def is_inside_docker() -> bool:
    """Check if running inside a Docker container."""
    return os.path.exists("/.dockerenv")


def get_postgres_password() -> str:
    """Get postgres password from environment or postgres container."""
    # First check local environment
    password = os.getenv('POSTGRES_PASSWORD')
    if password:
        return password

    # Try to get from postgres container
    try:
        result = subprocess.run(
            ["docker", "exec", "gaia-postgres", "printenv", "POSTGRES_PASSWORD"],
            capture_output=True, text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except Exception:
        pass

    return ""


def reexec_in_docker():
    """Re-execute this script inside the gaia-backend-dev container."""
    script_path = "/home/gaia/scripts/characters/migrate_characters_to_db.py"
    # Use -it only if we have a TTY, otherwise just -i
    docker_flags = "-it" if sys.stdin.isatty() else "-i"

    # Get postgres password and pass it to the container
    password = get_postgres_password()
    env_args = ["-e", f"POSTGRES_PASSWORD={password}"] if password else []

    args = ["docker", "exec"] + env_args + [docker_flags, "gaia-backend-dev", "python3", script_path] + sys.argv[1:]
    print(f"Re-executing inside Docker: {' '.join(args)}")
    result = subprocess.run(args)
    sys.exit(result.returncode)


# Auto-execute inside Docker if running on host
if not is_inside_docker():
    reexec_in_docker()

# Now we're inside Docker - imports will work with PYTHONPATH
from gaia.models.character import CharacterProfile as CharacterProfileDataclass
from gaia.models.character.npc_profile import NpcProfile as NpcProfileDataclass
from gaia.models.character.character_info import CharacterInfo
from gaia.models.character.enums import CharacterType, CharacterRole, CharacterStatus, VoiceArchetype
from gaia.infra.storage.character_repository import CharacterRepository
from gaia.mechanics.character.utils import CharacterDataConverter
from gaia.models.character_instance_db import CharacterCampaignInstance
from gaia.models.campaign_db import Campaign
from db.src.connection import db_manager
from sqlalchemy import select
import uuid as uuid_module

logger = logging.getLogger(__name__)


class CharacterMigration:
    """Handles migration of character data from disk to database."""

    def __init__(
        self,
        base_path: Optional[str] = None,
        dry_run: bool = False,
        verbose: bool = False,
    ):
        """Initialize the migration tool.

        Args:
            base_path: Base path for character storage (defaults to CAMPAIGN_STORAGE_PATH)
            dry_run: If True, preview changes without applying them
            verbose: Enable verbose logging
        """
        self.dry_run = dry_run
        self.verbose = verbose

        # Setup logging
        log_level = logging.DEBUG if verbose else logging.INFO
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

        # Get base path from environment if not provided
        if base_path is None:
            base_path = os.getenv('CAMPAIGN_STORAGE_PATH')
            if not base_path:
                raise ValueError("CAMPAIGN_STORAGE_PATH environment variable not set")

        self.base_path = Path(base_path)
        self.characters_path = self.base_path / "characters"
        self.profiles_path = self.base_path / "character_profiles"

        # Initialize repository (only if not dry run)
        if not dry_run:
            self.repository = CharacterRepository()
        else:
            self.repository = None

        self.converter = CharacterDataConverter()

        # Statistics
        self.stats = {
            'profiles_found': 0,
            'profiles_migrated': 0,
            'profiles_skipped': 0,
            'profiles_failed': 0,
            'characters_found': 0,
            'characters_migrated': 0,
            'characters_skipped': 0,
            'characters_failed': 0,
            'npcs_found': 0,
            'npcs_migrated': 0,
            'npcs_failed': 0,
        }

    def _load_json_file(self, file_path: Path) -> Optional[Dict[str, Any]]:
        """Load JSON data from a file.

        Args:
            file_path: Path to JSON file

        Returns:
            Parsed JSON data or None if failed
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load {file_path}: {e}")
            return None

    def _dict_to_character_profile(
        self,
        profile_data: Dict[str, Any]
    ) -> Optional[CharacterProfileDataclass]:
        """Convert profile dict to CharacterProfile dataclass.

        Args:
            profile_data: Profile dictionary from JSON

        Returns:
            CharacterProfile dataclass or None if conversion failed
        """
        try:
            # Parse character type
            char_type_str = profile_data.get('character_type', 'npc')
            try:
                char_type = CharacterType(char_type_str)
            except ValueError:
                char_type = CharacterType.NPC

            # Parse voice archetype
            voice_archetype = None
            if profile_data.get('voice_archetype'):
                try:
                    voice_archetype = VoiceArchetype(profile_data['voice_archetype'])
                except ValueError:
                    pass

            # Parse datetime fields
            first_created = profile_data.get('first_created')
            if isinstance(first_created, str):
                try:
                    first_created = datetime.fromisoformat(first_created)
                except:
                    first_created = datetime.now()
            elif not first_created:
                first_created = datetime.now()

            return CharacterProfileDataclass(
                character_id=profile_data.get('character_id') or profile_data.get('id'),
                name=profile_data.get('name', 'Unknown'),
                character_type=char_type,
                race=profile_data.get('race', 'human'),
                character_class=profile_data.get('character_class', 'adventurer'),
                base_level=profile_data.get('base_level', 1),
                voice_id=profile_data.get('voice_id'),
                voice_settings=profile_data.get('voice_settings', {}),
                voice_archetype=voice_archetype,
                portrait_url=profile_data.get('portrait_url'),
                portrait_path=profile_data.get('portrait_path'),
                portrait_prompt=profile_data.get('portrait_prompt'),
                additional_images=profile_data.get('additional_images', []),
                gender=profile_data.get('gender'),
                age_category=profile_data.get('age_category'),
                build=profile_data.get('build'),
                height_description=profile_data.get('height_description'),
                facial_expression=profile_data.get('facial_expression'),
                facial_features=profile_data.get('facial_features'),
                attire=profile_data.get('attire'),
                primary_weapon=profile_data.get('primary_weapon'),
                distinguishing_feature=profile_data.get('distinguishing_feature'),
                background_setting=profile_data.get('background_setting'),
                pose=profile_data.get('pose'),
                backstory=profile_data.get('backstory', ''),
                description=profile_data.get('description', ''),
                appearance=profile_data.get('appearance', ''),
                visual_description=profile_data.get('visual_description', ''),
                total_interactions=profile_data.get('total_interactions', 0),
                first_created=first_created,
            )
        except Exception as e:
            logger.error(f"Failed to convert profile data: {e}")
            return None

    def migrate_profiles(
        self,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
    ) -> int:
        """Migrate character profiles from disk to database.

        Args:
            user_id: User ID to assign as owner (None = system)
            user_email: User email for ownership

        Returns:
            Number of profiles migrated
        """
        if not self.profiles_path.exists():
            logger.warning(f"Profiles path not found: {self.profiles_path}")
            return 0

        logger.info(f"Migrating profiles from {self.profiles_path}")
        migrated = 0

        for profile_file in self.profiles_path.glob("*.json"):
            self.stats['profiles_found'] += 1

            # Load profile data
            profile_data = self._load_json_file(profile_file)
            if not profile_data:
                self.stats['profiles_failed'] += 1
                continue

            # Convert to dataclass
            profile = self._dict_to_character_profile(profile_data)
            if not profile:
                self.stats['profiles_failed'] += 1
                continue

            logger.info(f"Processing profile: {profile.character_id} ({profile.name})")

            if self.dry_run:
                logger.info(f"  [DRY RUN] Would migrate profile {profile.character_id}")
                self.stats['profiles_migrated'] += 1
                migrated += 1
                continue

            try:
                # Check if profile already exists
                existing_uuid = self.repository.get_profile_by_external_id_sync(profile.character_id)

                if existing_uuid:
                    logger.info(f"  Profile {profile.character_id} already exists, skipping")
                    self.stats['profiles_skipped'] += 1
                    continue

                # Create profile in database
                profile_uuid = self.repository.create_profile_sync(
                    profile,
                    user_id=user_id,
                    user_email=user_email,
                )

                logger.info(f"  ✓ Migrated profile {profile.character_id} (UUID: {profile_uuid})")
                self.stats['profiles_migrated'] += 1
                migrated += 1

            except Exception as e:
                logger.error(f"  ✗ Failed to migrate profile {profile.character_id}: {e}")
                self.stats['profiles_failed'] += 1

        return migrated

    def migrate_characters(
        self,
        campaign_id: Optional[str] = None,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
        create_profiles: bool = True,
    ) -> int:
        """Migrate character instances from disk to database.

        When create_profiles=True, this will also create character profiles
        for any characters that don't already have one in the database.
        Campaign instances are NOT created (would require campaign UUID mapping).

        Args:
            campaign_id: Optional campaign ID to filter characters
            user_id: User ID to assign as profile owner
            user_email: User email for profile ownership
            create_profiles: If True, create profiles for characters without one

        Returns:
            Number of characters migrated (profiles created)
        """
        if not self.characters_path.exists():
            logger.warning(f"Characters path not found: {self.characters_path}")
            return 0

        logger.info(f"Migrating characters from {self.characters_path}")
        migrated = 0

        for char_file in self.characters_path.glob("*.json"):
            self.stats['characters_found'] += 1

            # Load character data
            char_data = self._load_json_file(char_file)
            if not char_data:
                self.stats['characters_failed'] += 1
                continue

            # Skip if campaign filter doesn't match
            if campaign_id:
                char_campaigns = char_data.get('campaigns', [])
                if campaign_id not in char_campaigns:
                    continue

            character_id = char_data.get('character_id', char_file.stem)
            character_name = char_data.get('name', 'Unknown')

            logger.info(f"Processing character: {character_id} ({character_name})")

            if self.dry_run:
                logger.info(f"  [DRY RUN] Would migrate character {character_id}")
                self.stats['characters_migrated'] += 1
                migrated += 1
                continue

            if not create_profiles:
                # Skip if not creating profiles
                logger.info(f"  Skipping profile creation for {character_id} (create_profiles=False)")
                self.stats['characters_skipped'] += 1
                continue

            if not self.repository:
                logger.warning(f"  No repository available - skipping {character_id}")
                self.stats['characters_skipped'] += 1
                continue

            try:
                # Check if profile already exists
                existing_uuid = self.repository.get_profile_by_external_id_sync(character_id)

                if existing_uuid:
                    logger.info(f"  Profile {character_id} already exists, skipping")
                    self.stats['characters_skipped'] += 1
                    continue

                # Create profile from character data
                profile = self._dict_to_character_profile(char_data)
                if not profile:
                    self.stats['characters_failed'] += 1
                    continue

                # Create profile in database
                profile_uuid = self.repository.create_profile_sync(
                    profile,
                    user_id=user_id,
                    user_email=user_email,
                )

                logger.info(f"  ✓ Migrated character profile {character_id} (UUID: {profile_uuid})")
                self.stats['characters_migrated'] += 1
                migrated += 1

            except Exception as e:
                logger.error(f"  ✗ Failed to migrate character {character_id}: {e}")
                self.stats['characters_failed'] += 1

        return migrated

    def migrate_npcs(
        self,
        campaign_id: str,
        user_id: str,
        user_email: Optional[str] = None,
    ) -> int:
        """Migrate NPC profiles to database.

        Args:
            campaign_id: Campaign ID these NPCs belong to
            user_id: DM user ID
            user_email: DM email

        Returns:
            Number of NPCs migrated
        """
        # NPC migration would use NpcProfileStorage
        # For now, this is a placeholder
        logger.info("NPC migration not yet implemented")
        return 0

    def migrate_campaign_instances(self) -> int:
        """Migrate character-campaign associations from disk storage.

        Iterates through all campaign directories and creates CharacterCampaignInstance
        records linking character profiles to their campaigns.

        Returns:
            Number of campaign instances created
        """
        logger.info("Migrating campaign instances from campaign storage")

        # Initialize stats for campaign instances
        if 'instances_found' not in self.stats:
            self.stats['instances_found'] = 0
            self.stats['instances_created'] = 0
            self.stats['instances_skipped'] = 0
            self.stats['instances_failed'] = 0

        created = 0

        # Find all campaign directories
        campaign_dirs = list(self.base_path.glob("campaign_*"))
        logger.info(f"Found {len(campaign_dirs)} campaign directories")

        for campaign_dir in campaign_dirs:
            campaign_external_id = campaign_dir.name  # e.g., "campaign_213"

            # Check if characters directory exists
            characters_dir = campaign_dir / "data" / "characters"
            if not characters_dir.exists():
                logger.debug(f"No characters directory in {campaign_external_id}")
                continue

            # Get campaign UUID from database
            campaign_uuid = self._get_campaign_uuid(campaign_external_id)
            if not campaign_uuid:
                logger.warning(f"Campaign {campaign_external_id} not found in database, skipping")
                continue

            logger.info(f"Processing campaign {campaign_external_id} (UUID: {campaign_uuid})")

            # Process each character file
            for char_file in characters_dir.glob("*.json"):
                self.stats['instances_found'] += 1

                # Load character data
                char_data = self._load_json_file(char_file)
                if not char_data:
                    self.stats['instances_failed'] += 1
                    continue

                character_external_id = char_data.get('character_id', char_file.stem)
                character_name = char_data.get('name', 'Unknown')

                logger.info(f"  Processing character: {character_external_id} ({character_name})")

                if self.dry_run:
                    logger.info(f"    [DRY RUN] Would create campaign instance for {character_external_id}")
                    self.stats['instances_created'] += 1
                    created += 1
                    continue

                try:
                    # Get character profile UUID (method returns UUID directly, not profile object)
                    profile_uuid = self.repository.get_profile_by_external_id_sync(character_external_id)
                    if not profile_uuid:
                        logger.warning(f"    Profile {character_external_id} not found in database, skipping")
                        self.stats['instances_skipped'] += 1
                        continue

                    # Check if instance already exists
                    existing = self._get_existing_instance(profile_uuid, campaign_uuid)
                    if existing:
                        logger.info(f"    Instance already exists for {character_external_id} in {campaign_external_id}")
                        self.stats['instances_skipped'] += 1
                        continue

                    # Create campaign instance
                    instance = self._create_campaign_instance(char_data, profile_uuid, campaign_uuid)
                    if instance:
                        logger.info(f"    ✓ Created campaign instance for {character_external_id} (UUID: {instance.instance_id})")
                        self.stats['instances_created'] += 1
                        created += 1
                    else:
                        self.stats['instances_failed'] += 1

                except Exception as e:
                    logger.error(f"    ✗ Failed to create instance for {character_external_id}: {e}")
                    self.stats['instances_failed'] += 1

        return created

    def _get_campaign_uuid(self, external_campaign_id: str) -> Optional[uuid_module.UUID]:
        """Get campaign UUID from database by external ID.

        Args:
            external_campaign_id: Filesystem campaign ID (e.g., "campaign_213")

        Returns:
            Campaign UUID or None if not found
        """
        if self.dry_run:
            return uuid_module.uuid4()  # Return dummy UUID for dry run

        try:
            with db_manager.get_sync_session() as session:
                result = session.execute(
                    select(Campaign).where(Campaign.external_campaign_id == external_campaign_id)
                ).scalar_one_or_none()

                return result.campaign_id if result else None
        except Exception as e:
            logger.error(f"Failed to look up campaign {external_campaign_id}: {e}")
            return None

    def _get_existing_instance(
        self,
        character_id: uuid_module.UUID,
        campaign_id: uuid_module.UUID,
    ) -> Optional[CharacterCampaignInstance]:
        """Check if campaign instance already exists.

        Args:
            character_id: Character profile UUID
            campaign_id: Campaign UUID

        Returns:
            Existing instance or None
        """
        try:
            with db_manager.get_sync_session() as session:
                return session.execute(
                    select(CharacterCampaignInstance).where(
                        CharacterCampaignInstance.character_id == character_id,
                        CharacterCampaignInstance.campaign_id == campaign_id,
                    )
                ).scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to check existing instance: {e}")
            return None

    def _create_campaign_instance(
        self,
        char_data: Dict[str, Any],
        character_id: uuid_module.UUID,
        campaign_id: uuid_module.UUID,
    ) -> Optional[CharacterCampaignInstance]:
        """Create a CharacterCampaignInstance from character data.

        Args:
            char_data: Character data from JSON file
            character_id: Character profile UUID
            campaign_id: Campaign UUID

        Returns:
            Created instance or None if failed
        """
        try:
            # Parse status
            status_str = char_data.get('status', 'healthy')
            try:
                status = CharacterStatus(status_str)
            except ValueError:
                status = CharacterStatus.HEALTHY

            # Parse role
            role_str = char_data.get('character_role', 'player')
            try:
                role = CharacterRole(role_str)
            except ValueError:
                role = CharacterRole.PLAYER

            # Parse datetime fields
            first_appearance = None
            if char_data.get('first_appearance'):
                try:
                    first_appearance = datetime.fromisoformat(char_data['first_appearance'])
                except:
                    pass

            last_interaction = None
            if char_data.get('last_interaction'):
                try:
                    last_interaction = datetime.fromisoformat(char_data['last_interaction'])
                except:
                    pass

            # Create instance
            instance = CharacterCampaignInstance(
                character_id=character_id,
                campaign_id=campaign_id,
                current_level=char_data.get('level', 1),
                hit_points_current=char_data.get('hit_points_current', 10),
                hit_points_max=char_data.get('hit_points_max', 10),
                armor_class=char_data.get('armor_class', 10),
                status=status.value,
                status_effects=[e if isinstance(e, str) else e.get('value', e) for e in char_data.get('status_effects', [])],
                inventory=char_data.get('inventory', {}),
                abilities=char_data.get('abilities', {}),
                quests=char_data.get('quests', []),
                location=char_data.get('location'),
                dialog_history=char_data.get('dialog_history', []),
                character_role=role.value,
                capabilities=char_data.get('capabilities', 0),
                action_points=char_data.get('action_points'),
                combat_stats=char_data.get('combat_stats'),
                initiative_modifier=char_data.get('initiative_modifier', 0),
                hostile=char_data.get('hostile'),
                first_appearance=first_appearance,
                last_interaction=last_interaction,
                interaction_count=char_data.get('interaction_count', 0),
            )

            with db_manager.get_sync_session() as session:
                session.add(instance)
                session.commit()
                session.refresh(instance)
                return instance

        except Exception as e:
            logger.error(f"Failed to create campaign instance: {e}")
            return None

    def print_summary(self):
        """Print migration summary statistics."""
        print("\n" + "=" * 60)
        print("MIGRATION SUMMARY")
        print("=" * 60)

        if self.dry_run:
            print("MODE: DRY RUN (no changes applied)")
        else:
            print("MODE: LIVE MIGRATION")

        print("\nProfiles:")
        print(f"  Found:    {self.stats['profiles_found']}")
        print(f"  Migrated: {self.stats['profiles_migrated']}")
        print(f"  Skipped:  {self.stats['profiles_skipped']}")
        print(f"  Failed:   {self.stats['profiles_failed']}")

        print("\nCharacters:")
        print(f"  Found:    {self.stats['characters_found']}")
        print(f"  Migrated: {self.stats['characters_migrated']}")
        print(f"  Skipped:  {self.stats['characters_skipped']}")
        print(f"  Failed:   {self.stats['characters_failed']}")

        print("\nNPCs:")
        print(f"  Found:    {self.stats['npcs_found']}")
        print(f"  Migrated: {self.stats['npcs_migrated']}")
        print(f"  Failed:   {self.stats['npcs_failed']}")

        # Campaign instances stats (if migration was run)
        if 'instances_found' in self.stats:
            print("\nCampaign Instances:")
            print(f"  Found:    {self.stats['instances_found']}")
            print(f"  Created:  {self.stats['instances_created']}")
            print(f"  Skipped:  {self.stats['instances_skipped']}")
            print(f"  Failed:   {self.stats['instances_failed']}")

        print("=" * 60)


def main():
    """Main entry point for migration script."""
    parser = argparse.ArgumentParser(
        description="Migrate character storage from disk to PostgreSQL database",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Preview changes without applying them',
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging',
    )

    parser.add_argument(
        '--user-id',
        type=str,
        help='User ID to assign as owner (use "system" for system characters)',
    )

    parser.add_argument(
        '--email',
        type=str,
        help='User email for ownership',
    )

    parser.add_argument(
        '--campaign-id',
        type=str,
        help='Optional campaign ID filter for character instances',
    )

    parser.add_argument(
        '--profiles-only',
        action='store_true',
        help='Only migrate character profiles (not instances)',
    )

    parser.add_argument(
        '--characters-only',
        action='store_true',
        help='Only migrate character instances (not profiles)',
    )

    parser.add_argument(
        '--npcs-only',
        action='store_true',
        help='Only migrate NPC profiles',
    )

    parser.add_argument(
        '--base-path',
        type=str,
        help='Base path for character storage (defaults to CAMPAIGN_STORAGE_PATH)',
    )

    parser.add_argument(
        '--campaign-instances-only',
        action='store_true',
        help='Only migrate campaign instances (links between characters and campaigns)',
    )

    parser.add_argument(
        '--include-campaign-instances',
        action='store_true',
        help='Also migrate campaign instances after profiles/characters',
    )

    args = parser.parse_args()

    # Validate arguments
    if args.npcs_only and not args.campaign_id:
        parser.error("--npcs-only requires --campaign-id")

    if args.npcs_only and not args.user_id:
        parser.error("--npcs-only requires --user-id (DM ID)")

    # Initialize migration tool
    try:
        migration = CharacterMigration(
            base_path=args.base_path,
            dry_run=args.dry_run,
            verbose=args.verbose,
        )
    except Exception as e:
        print(f"Failed to initialize migration: {e}", file=sys.stderr)
        return 1

    # Run migration
    try:
        if args.profiles_only:
            migration.migrate_profiles(
                user_id=args.user_id,
                user_email=args.email,
            )
        elif args.characters_only:
            migration.migrate_characters(
                campaign_id=args.campaign_id,
                user_id=args.user_id,
                user_email=args.email,
            )
        elif args.npcs_only:
            migration.migrate_npcs(
                campaign_id=args.campaign_id,
                user_id=args.user_id,
                user_email=args.email,
            )
        elif args.campaign_instances_only:
            # Only migrate campaign instances
            migration.migrate_campaign_instances()
        else:
            # Migrate both profiles and characters
            migration.migrate_profiles(
                user_id=args.user_id,
                user_email=args.email,
            )
            migration.migrate_characters(
                campaign_id=args.campaign_id,
                user_id=args.user_id,
                user_email=args.email,
            )
            # Optionally migrate campaign instances
            if args.include_campaign_instances:
                migration.migrate_campaign_instances()

        # Print summary
        migration.print_summary()

        return 0

    except KeyboardInterrupt:
        print("\nMigration interrupted by user", file=sys.stderr)
        migration.print_summary()
        return 130
    except Exception as e:
        print(f"\nMigration failed: {e}", file=sys.stderr)
        migration.print_summary()
        return 1


if __name__ == '__main__':
    sys.exit(main())
