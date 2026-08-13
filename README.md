# GitServer Backup Script

Скрипт для работы с GitServer (GitLab) API: получение списка групп, репозиториев и выполнение бэкапа.

## Требования

- Python 3.8.7 или выше
- Git установлен в системе
- Personal Access Token или Private Token для GitServer

## Установка

```bash
pip install -r requirements.txt
```

## Использование

### Переменные окружения (опционально)

Можно установить переменные окружения для упрощения использования:

```bash
# Windows PowerShell
$env:GITSERVER_URL="https://gitlab.com"
$env:GITSERVER_TOKEN="your_token_here"
$env:GITSERVER_BACKUP_DIR="./backup"

# Linux/Mac
export GITSERVER_URL="https://gitlab.com"
export GITSERVER_TOKEN="your_token_here"
export GITSERVER_BACKUP_DIR="./backup"
```

### Список групп

```bash
python git_backup.py --list_group --server https://gitlab.com --token YOUR_TOKEN
```

### Список репозиториев

```bash
python git_backup.py --list_repo --server https://gitlab.com --token YOUR_TOKEN
```

### Бэкап репозиториев

```bash
python git_backup.py --backup --server https://gitlab.com --token YOUR_TOKEN --backup-dir ./backup
```

## Функциональность

### --list_group
Выводит в консоль все найденные группы на GitServer с их ID, именем и полным путем.

### --list_repo
Выводит в консоль все найденные репозитории на GitServer с их ID, именем и URL.

### --backup
Выполняет полный бэкап:
1. Для каждой группы создает каталог с именем группы (если еще не создан)
2. Для каждого репозитория из группы:
   - Делает `git clone` если репозиторий еще не склонирован
   - Делает `git pull` если репозиторий уже существует
3. Если клонирование невозможно, пытается скачать wiki проекта

## Структура бэкапа

```
backup/
├── group1/
│   ├── repo1/
│   │   └── (файлы репозитория)
│   └── repo2/
│       └── (файлы репозитория)
└── group2/
    └── repo3/
        └── (файлы репозитория)
```

## Получение токена

Для GitLab:
1. Зайдите в Settings → Access Tokens
2. Создайте Personal Access Token с правами `read_api`, `read_repository`
3. Используйте этот токен в параметре `--token`

## Примечания

- Скрипт использует GitLab API v4
- Для работы с другими Git серверами может потребоваться адаптация
- При ошибках клонирования автоматически пытается скачать wiki
- SSL сертификаты проверяются по умолчанию (можно отключить через `--no-verify-ssl`)



