"""Persistence adapters for user-authored creative resources."""

from dataclasses import dataclass
import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from .db.models import Collection as CollectionModel
from .db.models import UserPreset as UserPresetModel
from .db.models import UserTemplate as UserTemplateModel

SessionFactory = sessionmaker[Session]


def _list(value: str) -> list[str]:
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return []
    return [str(item) for item in decoded] if isinstance(decoded, list) else []


def _dict(value: str) -> dict[str, str]:
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return {str(key): str(item) for key, item in decoded.items()} if isinstance(decoded, dict) else {}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class UserTemplateRecord:
    id: str
    name: str
    description: str
    scope: str
    character_id: str | None
    template: str
    prompt: str
    preset_ids: list[str]
    created_at: datetime
    updated_at: datetime


@dataclass
class UserPresetRecord:
    id: str
    name: str
    description: str
    category: str
    conflict_group: str | None
    tags: list[str]
    settings: dict[str, str]
    created_at: datetime
    updated_at: datetime


@dataclass
class CollectionRecord:
    id: str
    name: str
    description: str
    character_id: str | None
    template_ids: list[str]
    preset_ids: list[str]
    created_at: datetime
    updated_at: datetime


class UserTemplateRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(self, name: str, description: str, scope: str, character_id: str | None, template: str, prompt: str, preset_ids: list[str]) -> UserTemplateRecord:
        now = utc_now()
        model = UserTemplateModel(
            id=uuid4().hex, name=name, description=description, scope=scope,
            character_id=character_id, template=template, prompt=prompt,
            preset_ids=json.dumps(preset_ids), created_at=now, updated_at=now,
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def get(self, resource_id: str) -> UserTemplateRecord | None:
        with self._session_factory() as session:
            model = session.get(UserTemplateModel, resource_id)
            return self._to_record(model) if model else None

    def list(self) -> list[UserTemplateRecord]:
        with self._session_factory() as session:
            models = session.query(UserTemplateModel).order_by(UserTemplateModel.updated_at.desc()).all()
            return [self._to_record(model) for model in models]

    def update(self, resource_id: str, **changes: object) -> UserTemplateRecord | None:
        with self._session_factory() as session:
            model = session.get(UserTemplateModel, resource_id)
            if model is None:
                return None
            for key, value in changes.items():
                if key == "preset_ids":
                    value = json.dumps(value)
                if value is not None:
                    setattr(model, key, value)
            model.updated_at = utc_now()
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    @staticmethod
    def _to_record(model: UserTemplateModel) -> UserTemplateRecord:
        return UserTemplateRecord(
            model.id, model.name, model.description, model.scope, model.character_id,
            model.template, model.prompt, _list(model.preset_ids), model.created_at, model.updated_at,
        )


class UserPresetRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(self, name: str, description: str, category: str, conflict_group: str | None, tags: list[str], settings: dict[str, str]) -> UserPresetRecord:
        now = utc_now()
        model = UserPresetModel(
            id="user_" + uuid4().hex[:27], name=name, description=description, category=category,
            conflict_group=conflict_group, tags=json.dumps(tags), settings=json.dumps(settings),
            created_at=now, updated_at=now,
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def get(self, resource_id: str) -> UserPresetRecord | None:
        with self._session_factory() as session:
            model = session.get(UserPresetModel, resource_id)
            return self._to_record(model) if model else None

    def list(self) -> list[UserPresetRecord]:
        with self._session_factory() as session:
            models = session.query(UserPresetModel).order_by(UserPresetModel.updated_at.desc()).all()
            return [self._to_record(model) for model in models]

    @staticmethod
    def _to_record(model: UserPresetModel) -> UserPresetRecord:
        return UserPresetRecord(
            model.id, model.name, model.description, model.category, model.conflict_group,
            _list(model.tags), _dict(model.settings), model.created_at, model.updated_at,
        )


class CollectionRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def create(self, name: str, description: str, character_id: str | None, template_ids: list[str], preset_ids: list[str]) -> CollectionRecord:
        now = utc_now()
        model = CollectionModel(
            id=uuid4().hex, name=name, description=description, character_id=character_id,
            template_ids=json.dumps(template_ids), preset_ids=json.dumps(preset_ids),
            created_at=now, updated_at=now,
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            session.refresh(model)
            return self._to_record(model)

    def list(self) -> list[CollectionRecord]:
        with self._session_factory() as session:
            models = session.query(CollectionModel).order_by(CollectionModel.updated_at.desc()).all()
            return [self._to_record(model) for model in models]

    @staticmethod
    def _to_record(model: CollectionModel) -> CollectionRecord:
        return CollectionRecord(
            model.id, model.name, model.description, model.character_id,
            _list(model.template_ids), _list(model.preset_ids), model.created_at, model.updated_at,
        )
