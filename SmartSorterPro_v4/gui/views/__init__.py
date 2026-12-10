"""SmartSorterPro application views."""

VIEW_METADATA = (
    ("dashboard", "Обзор", "Dashboard", "Состояние рабочей папки и следующий безопасный шаг."),
    ("analysis", "Анализ", "Analysis", "Предварительная оценка без перемещения файлов."),
    ("sorting", "Сортировка", "Sorting", "Запуск, отмена и контроль фактической операции."),
    ("protection", "Защита", "Project Protection", "Какие проектные данные остаются нетронутыми."),
    ("history", "История", "Operation History", "Глобальный архив завершённых операций, только для чтения."),
    ("recovery", "Восстановление", "Recovery Journal", "Текущий журнал восстановления выбранной папки."),
    ("monitoring", "Мониторинг", "Monitoring", "Автоматическое наблюдение за одной рабочей папкой."),
    ("settings", "Настройки", "Settings", "Внешний вид и сведения о текущей конфигурации."),
)

VIEW_IDS = tuple(item[0] for item in VIEW_METADATA)
