"""Pure, validated edits for the supported SmartSorterPro category settings."""

from copy import deepcopy
import re

from .config_loader import DEFAULT_CONFIG


MAP_FIELDS = ("extensions", "folder_aliases", "name_patterns")
BUILTIN_CATEGORIES = frozenset(DEFAULT_CONFIG["extensions"])
_RESERVED_COMPONENTS = {
    "_unsorted",
    ".smartsorterpro_quarantine",
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{index}" for index in range(1, 10)),
    *(f"lpt{index}" for index in range(1, 10)),
}
_COMPONENT_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_EXTENSION = re.compile(r"^\.[A-Za-z0-9][A-Za-z0-9_+-]*$")


class ConfigEditError(ValueError):
    """Raised when an edit would create an invalid or ambiguous configuration."""

    def __init__(self, errors):
        self.errors = tuple(str(error) for error in errors)
        super().__init__("; ".join(self.errors))


def _valid_component(value):
    if not isinstance(value, str) or not value or value != value.strip():
        return False
    if value in {".", ".."} or value.endswith((".", " ")):
        return False
    if _COMPONENT_INVALID.search(value):
        return False
    device_name = value.split(".", 1)[0].casefold()
    return device_name not in _RESERVED_COMPONENTS


def _normalise_values(values, *, field):
    if values is None:
        values = []
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, (list, tuple)):
        raise ConfigEditError((f"{field}: ожидается список строк.",))
    result = []
    seen = set()
    for raw in values:
        if not isinstance(raw, str) or not raw.strip():
            raise ConfigEditError((f"{field}: пустые и нестроковые значения запрещены.",))
        value = raw.strip()
        if field == "extensions":
            value = value.lower()
            if not _EXTENSION.fullmatch(value):
                raise ConfigEditError((
                    f"Некорректное расширение {raw!r}: используйте формат .ext.",
                ))
        elif field == "folder_aliases":
            if not _valid_component(value):
                raise ConfigEditError((
                    f"Небезопасное имя папки-псевдонима: {raw!r}.",
                ))
        key = value.casefold()
        if key not in seen:
            result.append(value)
            seen.add(key)
    return result


def validate_editable_config(config):
    """Return all supported-field validation errors without mutating config."""
    if not isinstance(config, dict):
        return ("Корень конфигурации должен быть объектом.",)

    errors = []
    category_names = {}
    maps = {}

    for field in MAP_FIELDS:
        value = config.get(field, {})
        if not isinstance(value, dict):
            errors.append(f"{field}: ожидается объект категорий.")
            maps[field] = {}
            continue
        maps[field] = value
        for category, values in value.items():
            if not _valid_component(category):
                errors.append(f"{field}: небезопасное имя категории {category!r}.")
                continue
            folded = category.casefold()
            previous = category_names.get(folded)
            if previous is not None and previous != category:
                errors.append(
                    f"Категория {category!r} отличается регистром от {previous!r}."
                )
            else:
                category_names[folded] = category

            if not isinstance(values, list):
                errors.append(f"{field}.{category}: ожидается список.")
                continue
            seen = set()
            for item in values:
                if not isinstance(item, str) or not item.strip():
                    errors.append(f"{field}.{category}: найдены пустые значения.")
                    continue
                normalised = item.strip()
                if field == "extensions":
                    if not _EXTENSION.fullmatch(normalised):
                        errors.append(
                            f"{field}.{category}: некорректное расширение {item!r}."
                        )
                        continue
                    normalised = normalised.lower()
                elif field == "folder_aliases":
                    if not _valid_component(normalised):
                        errors.append(
                            f"{field}.{category}: небезопасный псевдоним {item!r}."
                        )
                        continue
                key = normalised.casefold()
                if key in seen:
                    errors.append(
                        f"{field}.{category}: повторяется значение {normalised!r}."
                    )
                seen.add(key)

    extension_owner = {}
    for category, values in maps["extensions"].items():
        if not isinstance(values, list):
            continue
        for extension in values:
            if not isinstance(extension, str):
                continue
            key = extension.strip().casefold()
            owner = extension_owner.get(key)
            if owner is not None and owner != category:
                errors.append(
                    f"Расширение {extension!r} назначено категориям "
                    f"{owner!r} и {category!r}; оставьте одного владельца."
                )
            else:
                extension_owner[key] = category

    pattern_owner = {}
    for category, values in maps["name_patterns"].items():
        if not isinstance(values, list):
            continue
        for pattern in values:
            if not isinstance(pattern, str) or not pattern.strip():
                continue
            key = pattern.strip().casefold()
            owner = pattern_owner.get(key)
            if owner is not None and owner != category:
                errors.append(
                    f"Правило имени {pattern!r} неоднозначно между "
                    f"категориями {owner!r} и {category!r}."
                )
            else:
                pattern_owner[key] = category

    date_categories = config.get("date_sort_categories", [])
    if not isinstance(date_categories, list):
        errors.append("date_sort_categories: ожидается список категорий.")
    else:
        seen_dates = set()
        for category in date_categories:
            if not isinstance(category, str) or not category.strip():
                errors.append("date_sort_categories: найдена пустая категория.")
                continue
            key = category.casefold()
            canonical = category_names.get(key)
            if canonical is None:
                errors.append(
                    f"Категория {category!r} в date_sort_categories не существует."
                )
            elif category != canonical:
                errors.append(
                    f"Категория {category!r} должна совпадать по регистру с {canonical!r}."
                )
            if key in seen_dates:
                errors.append(
                    f"Категория {category!r} повторяется в date_sort_categories."
                )
            seen_dates.add(key)

    return tuple(dict.fromkeys(errors))


def _raise_if_invalid(config):
    errors = validate_editable_config(config)
    if errors:
        raise ConfigEditError(errors)


def _require_category_name(name):
    if not _valid_component(name):
        raise ConfigEditError((
            "Имя категории должно быть безопасным именем одной папки.",
        ))
    return name


def _all_categories(config):
    result = set()
    for field in MAP_FIELDS:
        values = config.get(field, {})
        if isinstance(values, dict):
            result.update(values)
    return result


def _require_custom_category(name, action):
    if name in BUILTIN_CATEGORIES:
        raise ConfigEditError((
            f"Встроенную категорию {name!r} нельзя {action}: "
            "её имя используется встроенным классификатором.",
        ))


def add_category(
    config,
    name,
    *,
    extensions=(),
    folder_aliases=(),
    name_patterns=(),
    date_sort=False,
):
    """Return a detached config with a new user category and all references."""
    _require_category_name(name)
    if not isinstance(config, dict):
        raise ConfigEditError(("Конфигурация должна быть объектом.",))
    candidate = deepcopy(config)
    if any(item.casefold() == name.casefold() for item in _all_categories(candidate)):
        raise ConfigEditError((f"Категория {name!r} уже существует.",))

    for field in MAP_FIELDS:
        if not isinstance(candidate.get(field, {}), dict):
            raise ConfigEditError((f"{field}: конфигурация повреждена.",))
        candidate.setdefault(field, {})

    normalised_extensions = _normalise_values(extensions, field="extensions")
    normalised_patterns = _normalise_values(name_patterns, field="name_patterns")
    if not normalised_extensions and not normalised_patterns:
        raise ConfigEditError((
            "Добавьте хотя бы одно расширение или правило имени файла.",
        ))
    candidate["extensions"][name] = normalised_extensions
    candidate["folder_aliases"][name] = _normalise_values(
        folder_aliases, field="folder_aliases"
    )
    candidate["name_patterns"][name] = normalised_patterns
    dates = candidate.get("date_sort_categories", [])
    if not isinstance(dates, list):
        raise ConfigEditError(("date_sort_categories: конфигурация повреждена.",))
    if date_sort:
        candidate["date_sort_categories"] = [*dates, name]
    _raise_if_invalid(candidate)
    return candidate


def rename_category(config, old_name, new_name):
    """Rename one user category atomically across every supported reference."""
    _require_category_name(new_name)
    _require_custom_category(old_name, "переименовать")
    if not isinstance(config, dict):
        raise ConfigEditError(("Конфигурация должна быть объектом.",))
    candidate = deepcopy(config)
    categories = _all_categories(candidate)
    if old_name not in categories:
        raise ConfigEditError((f"Категория {old_name!r} не найдена.",))
    if any(
        item.casefold() == new_name.casefold() and item != old_name
        for item in categories
    ):
        raise ConfigEditError((f"Категория {new_name!r} уже существует.",))

    for field in MAP_FIELDS:
        mapping = candidate.get(field, {})
        if not isinstance(mapping, dict):
            raise ConfigEditError((f"{field}: конфигурация повреждена.",))
        if old_name in mapping:
            renamed = {}
            for key, value in mapping.items():
                renamed[new_name if key == old_name else key] = value
            candidate[field] = renamed

    dates = candidate.get("date_sort_categories", [])
    if not isinstance(dates, list):
        raise ConfigEditError(("date_sort_categories: конфигурация повреждена.",))
    candidate["date_sort_categories"] = [
        new_name if item == old_name else item for item in dates
    ]
    _raise_if_invalid(candidate)
    return candidate


def delete_category(config, name):
    """Remove a user category and all references; built-in names remain stable."""
    _require_custom_category(name, "удалить")
    if not isinstance(config, dict):
        raise ConfigEditError(("Конфигурация должна быть объектом.",))
    candidate = deepcopy(config)
    if name not in _all_categories(candidate):
        raise ConfigEditError((f"Категория {name!r} не найдена.",))
    for field in MAP_FIELDS:
        mapping = candidate.get(field, {})
        if not isinstance(mapping, dict):
            raise ConfigEditError((f"{field}: конфигурация повреждена.",))
        mapping.pop(name, None)
    dates = candidate.get("date_sort_categories", [])
    if not isinstance(dates, list):
        raise ConfigEditError(("date_sort_categories: конфигурация повреждена.",))
    candidate["date_sort_categories"] = [
        item for item in dates if item != name
    ]
    _raise_if_invalid(candidate)
    return candidate


def update_category(
    config,
    name,
    *,
    extensions,
    folder_aliases,
    name_patterns,
    date_sort,
):
    """Replace one category's supported rules on a detached config copy."""
    if not isinstance(config, dict):
        raise ConfigEditError(("Конфигурация должна быть объектом.",))
    candidate = deepcopy(config)
    if name not in _all_categories(candidate):
        raise ConfigEditError((f"Категория {name!r} не найдена.",))

    for field in MAP_FIELDS:
        if not isinstance(candidate.get(field, {}), dict):
            raise ConfigEditError((f"{field}: конфигурация повреждена.",))
        candidate.setdefault(field, {})

    normalised_extensions = _normalise_values(extensions, field="extensions")
    normalised_patterns = _normalise_values(name_patterns, field="name_patterns")
    if not normalised_extensions and not normalised_patterns:
        raise ConfigEditError((
            "У категории должно остаться хотя бы одно расширение или правило имени файла.",
        ))
    candidate["extensions"][name] = normalised_extensions
    candidate["folder_aliases"][name] = _normalise_values(
        folder_aliases, field="folder_aliases"
    )
    candidate["name_patterns"][name] = normalised_patterns
    dates = candidate.get("date_sort_categories", [])
    if not isinstance(dates, list):
        raise ConfigEditError(("date_sort_categories: конфигурация повреждена.",))
    dates = [item for item in dates if item != name]
    if date_sort:
        dates.append(name)
    candidate["date_sort_categories"] = dates
    _raise_if_invalid(candidate)
    return candidate


def build_category_candidate(
    config,
    old_name,
    new_name,
    *,
    extensions,
    folder_aliases,
    name_patterns,
    date_sort,
):
    """Build and validate one complete create/rename/update transaction."""
    if old_name is None:
        return add_category(
            config,
            new_name,
            extensions=extensions,
            folder_aliases=folder_aliases,
            name_patterns=name_patterns,
            date_sort=date_sort,
        )
    candidate = deepcopy(config)
    if old_name != new_name:
        candidate = rename_category(candidate, old_name, new_name)
    return update_category(
        candidate,
        new_name,
        extensions=extensions,
        folder_aliases=folder_aliases,
        name_patterns=name_patterns,
        date_sort=date_sort,
    )
