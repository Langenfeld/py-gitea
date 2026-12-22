import copy
from typing import TYPE_CHECKING, Any
from .exceptions import (
    ObjectIsInvalid,
    MissingEqualyImplementation,
    RawRequestEndpointMissing,
)

if TYPE_CHECKING:
    from gitea import Gitea


class ReadonlyApiObject:
    API_OBJECT = ""

    def __init__(self, gitea: "Gitea"):
        self.gitea: "Gitea" = gitea
        self.deleted = False  # set if .delete was called, so that an exception is risen

    def __str__(self):
        return f"GiteaAPIObject ({type(self)})"

    def __eq__(self, other: "ApiObject"):
        """Compare only fields that are part of the gitea-data identity"""
        raise MissingEqualyImplementation()

    def __hash__(self):
        """Hash only fields that are part of the gitea-data identity"""
        raise MissingEqualyImplementation()

    _fields_to_parsers = {}

    @classmethod
    def request(cls, gitea: "Gitea"):
        if cls.API_OBJECT:
            return cls._request(gitea, [])
        else:
            raise RawRequestEndpointMissing()

    @classmethod
    def _request(cls, gitea: "Gitea", args) -> "ReadonlyApiObject":
        result = cls._get_gitea_api_object(gitea, args)
        api_object = cls.parse_response(gitea, result)
        return api_object

    @classmethod
    def _get_gitea_api_object(cls, gitea: "Gitea", args) -> dict:
        """Retrieving an object always as GET_API_OBJECT"""
        return gitea.requests_get(cls.API_OBJECT.format(**args))

    # noinspection PyTypeChecker
    @classmethod
    def parse_response(
        cls, gitea: "Gitea", result: dict, inject_fields: dict[str, Any] | None = None
    ) -> "ReadonlyApiObject":
        api_object: "ApiObject" = cls(gitea)
        cls._initialize(gitea, api_object, result, inject_fields)
        return api_object

    @classmethod
    def _initialize(
        cls, gitea: "Gitea", api_object: "ReadonlyApiObject", result: dict, inject_fields: dict[str, Any] | None = None
    ):
        inject_fields = inject_fields or {}
        # add all fields that are parsable from the request
        for name, value in result.items():
            if name in cls._fields_to_parsers and value is not None:
                parse_func = cls._fields_to_parsers[name]
                value = parse_func(gitea, value)
            cls._add_read_property(name, value, api_object)
        # add all patchable fields missing in the request to be writable
        for name in cls._fields_to_parsers.keys():
            if not hasattr(api_object, name):
                # Checking for property allows api objects to have the correct fields for typing
                #   being replaced by getters and setters a soon as such object is instantiated
                cls._add_read_property(name, None, api_object)
        # add fields injected additionally (usually to keep connection to e.g. repositories and owners)
        for name, value in inject_fields.items():
            if not hasattr(api_object, name):
                cls._add_read_property(name, value, api_object)

    @classmethod
    def _add_read_property(cls, name: str, value: Any, api_object: "ApiObject"):
        if not hasattr(api_object, name):
            # Checking for property allows api objects to have the correct fields for typing
            #   being replaced by getters and setters a soon as such object is instantiated
            setattr(api_object, "_" + name, value)
            prop = property((lambda n: lambda self: self._get_var(n))(name))
            setattr(cls, name, prop)
        else:
            raise AttributeError(f"Attribute {name} already exists on api object.")

    def _get_var(self, name):
        if self.deleted:
            raise ObjectIsInvalid()
        return getattr(self, "_" + name)


class ApiObject(ReadonlyApiObject):
    _patchable_fields = set()

    def __init__(self, gitea):
        super().__init__(gitea)
        self._dirty_fields = set()
        # copies of mutable patchable values (lists, dicts, sets) as last known by gitea,
        # so that in-place edits such as list.append are detected as changes
        self._original_values = {}

    def commit(self):
        raise NotImplementedError()

    _parsers_to_fields = {}

    def _snapshot_mutable_fields(self):
        self._original_values = {}
        for name in self._patchable_fields:
            value = getattr(self, "_" + name, None)
            if isinstance(value, (list, dict, set)):
                self._original_values[name] = copy.copy(value)

    def _reset_dirty_fields(self):
        """Mark the current field values as the state known by gitea (e.g. after a commit)."""
        self._dirty_fields = set()
        self._snapshot_mutable_fields()

    def get_dirty_fields(self):
        dirty_fields = set(self._dirty_fields)
        for field, original in self._original_values.items():
            if getattr(self, "_" + field) != original:
                dirty_fields.add(field)
        dirty_fields_values = {}
        for field in dirty_fields:
            value = getattr(self, field)
            if field in self._parsers_to_fields:
                dirty_fields_values[field] = self._parsers_to_fields[field](value)
            else:
                dirty_fields_values[field] = value
        return dirty_fields_values

    @classmethod
    def _initialize(cls, gitea, api_object, result, inject_fields: dict[str, Any] | None = None):
        super()._initialize(gitea, api_object, result, inject_fields)
        for name in cls._patchable_fields:
            cls._add_write_property(name, None, api_object)
        api_object._snapshot_mutable_fields()

    @classmethod
    def _add_write_property(cls, name, value, api_object):
        if not hasattr(api_object, "_" + name):
            setattr(api_object, "_" + name, value)
        prop = property(
            (lambda n: lambda self: self._get_var(n))(name),
            (lambda n: lambda self, v: self.__set_var(n, v))(name),
        )
        setattr(cls, name, prop)

    def __set_var(self, name, i):
        if self.deleted:
            raise ObjectIsInvalid()
        self._dirty_fields.add(name)
        setattr(self, "_" + name, i)
