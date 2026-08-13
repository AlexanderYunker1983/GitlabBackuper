#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для работы с GitServer (GitLab):
- Список групп
- Список репозиториев
- Бэкап репозиториев и wiki
"""

import argparse
import os
import sys
import subprocess
import requests
from pathlib import Path
from typing import List, Dict, Optional
import json


class GitServerClient:
    """Клиент для работы с GitServer API (GitLab)"""
    
    def __init__(self, server_url: str, token: str, verify_ssl: bool = True):
        """
        Инициализация клиента
        
        Args:
            server_url: URL GitServer (например, https://gitlab.com)
            token: Personal Access Token или Private Token
            verify_ssl: Проверять SSL сертификаты
        """
        self.server_url = server_url.rstrip('/')
        self.token = token
        self.verify_ssl = verify_ssl
        self.headers = {
            'PRIVATE-TOKEN': token,
            'Content-Type': 'application/json'
        }
        self.api_url = f"{self.server_url}/api/v4"
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> List[Dict]:
        """
        Выполняет запрос к API
        
        Args:
            endpoint: API endpoint (например, /groups)
            params: Параметры запроса
            
        Returns:
            Список результатов
        """
        url = f"{self.api_url}{endpoint}"
        all_results = []
        page = 1
        per_page = 100
        
        while True:
            request_params = {'page': page, 'per_page': per_page}
            if params:
                request_params.update(params)
            
            try:
                response = requests.get(
                    url,
                    headers=self.headers,
                    params=request_params,
                    verify=self.verify_ssl
                )
                response.raise_for_status()
                
                data = response.json()
                if isinstance(data, list):
                    all_results.extend(data)
                else:
                    all_results.append(data)
                
                # Проверяем, есть ли еще страницы
                total_pages = int(response.headers.get('X-Total-Pages', 1))
                if page >= total_pages:
                    break
                page += 1
                
            except requests.exceptions.RequestException as e:
                print(f"Ошибка при запросе к API: {e}", file=sys.stderr)
                if hasattr(e.response, 'text'):
                    print(f"Ответ сервера: {e.response.text}", file=sys.stderr)
                raise
        
        return all_results
    
    def list_groups(self) -> List[Dict]:
        """
        Получает список всех групп
        
        Returns:
            Список групп
        """
        return self._make_request('/groups')
    
    def list_repositories(self, group_id: Optional[int] = None) -> List[Dict]:
        """
        Получает список репозиториев
        
        Args:
            group_id: ID группы (опционально, для фильтрации)
            
        Returns:
            Список репозиториев
        """
        if group_id:
            # Получаем репозитории конкретной группы
            return self._make_request(f'/groups/{group_id}/projects')
        else:
            # Получаем все репозитории
            return self._make_request('/projects')
    
    def get_group_repositories(self, group_id: int) -> List[Dict]:
        """
        Получает репозитории конкретной группы
        
        Args:
            group_id: ID группы
            
        Returns:
            Список репозиториев группы
        """
        return self._make_request(f'/groups/{group_id}/projects')
    
    def _add_token_to_url(self, url: str) -> str:
        """
        Добавляет токен в URL репозитория для аутентификации
        
        Args:
            url: Исходный URL репозитория
            
        Returns:
            URL с токеном
        """
        from urllib.parse import urlparse, urlunparse
        
        parsed = urlparse(url)
        
        # Если токен уже есть в URL, возвращаем как есть
        if parsed.username:
            return url
        
        # Определяем схему и хост
        scheme = parsed.scheme
        netloc = parsed.netloc
        
        # Для HTTP/HTTPS добавляем токен через oauth2
        if scheme in ('http', 'https'):
            # Формат: http://oauth2:TOKEN@host/path
            netloc = f'oauth2:{self.token}@{netloc}'
        elif scheme == 'ssh':
            # Для SSH используем HTTPS с токеном вместо SSH
            scheme = 'https'
            netloc = f'oauth2:{self.token}@{netloc}'
        
        # Собираем URL обратно
        new_parsed = parsed._replace(scheme=scheme, netloc=netloc)
        return urlunparse(new_parsed)
    
    def download_wiki(self, project_id: int, output_dir: Path) -> bool:
        """
        Скачивает wiki проекта
        
        Args:
            project_id: ID проекта
            output_dir: Каталог для сохранения wiki
            
        Returns:
            True если успешно, False в противном случае
        """
        try:
            # Получаем информацию о проекте
            project_info = self._make_request(f'/projects/{project_id}')
            if not project_info:
                return False
            
            project = project_info[0] if isinstance(project_info, list) else project_info
            wiki_url = project.get('web_url', '').rstrip('/') + '.wiki.git'
            
            # Преобразуем HTTP URL в SSH формат, если нужно
            if wiki_url.startswith('http://') or wiki_url.startswith('https://'):
                # Преобразуем в SSH формат
                from urllib.parse import urlparse
                parsed = urlparse(wiki_url)
                host = parsed.netloc
                path = parsed.path.lstrip('/')
                if path.endswith('.git'):
                    path = path[:-4]
                wiki_url = f'git@{host}:{path}.git'
            
            # Пытаемся клонировать wiki
            wiki_dir = output_dir / 'wiki'
            wiki_dir.mkdir(parents=True, exist_ok=True)
            
            # Настраиваем окружение для неинтерактивного режима Git
            env = os.environ.copy()
            env['GIT_TERMINAL_PROMPT'] = '0'
            env['GIT_ASKPASS'] = 'echo'
            
            if wiki_dir.exists() and any(wiki_dir.iterdir()):
                # Если wiki уже существует, делаем pull
                # Обновляем remote URL если нужно
                subprocess.run(
                    ['git', 'remote', 'set-url', 'origin', wiki_url],
                    cwd=wiki_dir,
                    capture_output=True,
                    text=True
                )
                
                result = subprocess.run(
                    ['git', 'pull'],
                    cwd=wiki_dir,
                    capture_output=True,
                    text=True,
                    env=env
                )
            else:
                # Клонируем wiki
                result = subprocess.run(
                    ['git', 'clone', wiki_url, str(wiki_dir)],
                    capture_output=True,
                    text=True,
                    env=env
                )
            
            if result.returncode == 0:
                print(f"  ✓ Wiki скачан: {wiki_dir}")
                return True
            else:
                print(f"  ✗ Ошибка при скачивании wiki: {result.stderr}", file=sys.stderr)
                return False
                
        except Exception as e:
            print(f"  ✗ Ошибка при скачивании wiki: {e}", file=sys.stderr)
            return False


class GitBackup:
    """Класс для выполнения бэкапа репозиториев"""
    
    def __init__(self, client: GitServerClient, backup_dir: Path):
        """
        Инициализация
        
        Args:
            client: Клиент GitServer
            backup_dir: Базовый каталог для бэкапа
        """
        self.client = client
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
    
    def _convert_to_ssh_url(self, url: str) -> str:
        """
        Преобразует HTTP/HTTPS URL в SSH формат git@host:path
        
        Args:
            url: Исходный URL репозитория (HTTP/HTTPS)
            
        Returns:
            SSH URL в формате git@host:path.git
        """
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        
        # Если уже SSH URL, возвращаем как есть
        if url.startswith('git@') or parsed.scheme == 'ssh':
            return url
        
        # Извлекаем хост и путь
        host = parsed.netloc
        path = parsed.path
        
        # Убираем начальный слэш из пути и .git в конце если есть
        path = path.lstrip('/')
        if path.endswith('.git'):
            path = path[:-4]
        
        # Формируем SSH URL: git@host:path.git
        ssh_url = f'git@{host}:{path}.git'
        
        return ssh_url
    
    def clone_or_pull(self, repo_url: str, repo_path: Path) -> bool:
        """
        Клонирует репозиторий или делает pull если он уже существует
        
        Args:
            repo_url: URL репозитория
            repo_path: Путь для клонирования
            
        Returns:
            True если успешно, False в противном случае
        """
        try:
            # Преобразуем HTTP URL в SSH, если нужно
            if repo_url.startswith('http://') or repo_url.startswith('https://'):
                repo_url = self._convert_to_ssh_url(repo_url)
            
            # Настраиваем окружение для неинтерактивного режима Git
            env = os.environ.copy()
            env['GIT_TERMINAL_PROMPT'] = '0'
            env['GIT_ASKPASS'] = 'echo'  # Отключаем запрос пароля
            
            if repo_path.exists() and any(repo_path.iterdir()):
                # Репозиторий уже существует, делаем pull
                # Обновляем remote URL если нужно
                subprocess.run(
                    ['git', 'remote', 'set-url', 'origin', repo_url],
                    cwd=repo_path,
                    capture_output=True,
                    text=True
                )
                
                result = subprocess.run(
                    ['git', 'pull'],
                    cwd=repo_path,
                    capture_output=True,
                    text=True,
                    env=env
                )
                if result.returncode == 0:
                    print(f"  ✓ Обновлен: {repo_path.name}")
                    return True
                else:
                    print(f"  ✗ Ошибка при pull: {result.stderr}", file=sys.stderr)
                    return False
            else:
                # Клонируем репозиторий
                result = subprocess.run(
                    ['git', 'clone', repo_url, str(repo_path)],
                    capture_output=True,
                    text=True,
                    env=env
                )
                if result.returncode == 0:
                    print(f"  ✓ Клонирован: {repo_path.name}")
                    return True
                else:
                    # Выводим более подробную информацию об ошибке
                    error_msg = result.stderr if result.stderr else result.stdout
                    print(f"  ✗ Ошибка при клонировании: {error_msg}", file=sys.stderr)
                    return False
        except Exception as e:
            print(f"  ✗ Ошибка: {e}", file=sys.stderr)
            return False
    
    def backup(self):
        """Выполняет бэкап всех групп и репозиториев"""
        print("Начинаем бэкап...")
        
        # Получаем все группы
        groups = self.client.list_groups()
        print(f"Найдено групп: {len(groups)}")
        
        for group in groups:
            group_name = group.get('name', group.get('path', 'unknown'))
            group_id = group.get('id')
            group_path = group.get('full_path', group_name)
            
            print(f"\nОбработка группы: {group_name}")
            
            # Создаем каталог для группы
            group_dir = self.backup_dir / group_path.replace('/', '_')
            group_dir.mkdir(parents=True, exist_ok=True)
            print(f"  Каталог: {group_dir}")
            
            # Получаем репозитории группы
            try:
                repos = self.client.get_group_repositories(group_id)
                print(f"  Найдено репозиториев: {len(repos)}")
                
                for repo in repos:
                    repo_name = repo.get('name', 'unknown')
                    # Сначала пытаемся получить SSH URL, если нет - используем HTTP и преобразуем
                    repo_url = repo.get('ssh_url_to_repo') or repo.get('http_url_to_repo')
                    repo_path = group_dir / repo_name
                    
                    if not repo_url:
                        print(f"  ✗ Пропущен {repo_name}: нет URL")
                        continue
                    
                    print(f"  Репозиторий: {repo_name}")
                    
                    # Преобразуем HTTP URL в SSH формат, если нужно
                    if repo_url.startswith('http://') or repo_url.startswith('https://'):
                        repo_url = self._convert_to_ssh_url(repo_url)
                    
                    # Пытаемся клонировать или обновить
                    success = self.clone_or_pull(repo_url, repo_path)
                    
                    # Если клонирование не удалось, пытаемся скачать wiki
                    if not success:
                        project_id = repo.get('id')
                        if project_id:
                            print(f"  Попытка скачать wiki для {repo_name}...")
                            self.client.download_wiki(project_id, repo_path)
            except Exception as e:
                print(f"  ✗ Ошибка при обработке группы {group_name}: {e}", file=sys.stderr)
        
        print("\nБэкап завершен!")


def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(
        description='Скрипт для работы с GitServer (GitLab)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Список групп
  python git_backup.py --list_group --server https://gitlab.com --token YOUR_TOKEN
  
  # Список репозиториев
  python git_backup.py --list_repo --server https://gitlab.com --token YOUR_TOKEN
  
  # Бэкап
  python git_backup.py --backup --server https://gitlab.com --token YOUR_TOKEN --backup-dir ./backup

Переменные окружения:
  GITSERVER_URL - URL GitServer (альтернатива --server)
  GITSERVER_TOKEN - Token для доступа (альтернатива --token)
  GITSERVER_BACKUP_DIR - Каталог для бэкапа (альтернатива --backup-dir)
        """
    )
    
    parser.add_argument(
        '--list_group',
        action='store_true',
        help='Вывести список всех групп'
    )
    parser.add_argument(
        '--list_repo',
        action='store_true',
        help='Вывести список всех репозиториев'
    )
    parser.add_argument(
        '--backup',
        action='store_true',
        help='Выполнить бэкап репозиториев'
    )
    parser.add_argument(
        '--server',
        type=str,
        default=os.getenv('GITSERVER_URL', ''),
        help='URL GitServer (например, https://gitlab.com)'
    )
    parser.add_argument(
        '--token',
        type=str,
        default=os.getenv('GITSERVER_TOKEN', ''),
        help='Personal Access Token или Private Token'
    )
    parser.add_argument(
        '--backup-dir',
        type=str,
        default=os.getenv('GITSERVER_BACKUP_DIR', './backup'),
        help='Каталог для сохранения бэкапа (по умолчанию: ./backup)'
    )
    parser.add_argument(
        '--no-verify-ssl',
        action='store_true',
        help='Не проверять SSL сертификаты'
    )
    
    args = parser.parse_args()
    
    # Проверяем, что указан хотя бы один параметр действия
    if not (args.list_group or args.list_repo or args.backup):
        parser.print_help()
        sys.exit(1)
    
    # Проверяем обязательные параметры
    if not args.server:
        print("Ошибка: необходимо указать --server или установить GITSERVER_URL", file=sys.stderr)
        sys.exit(1)
    
    if not args.token:
        print("Ошибка: необходимо указать --token или установить GITSERVER_TOKEN", file=sys.stderr)
        sys.exit(1)
    
    # Создаем клиент
    client = GitServerClient(
        server_url=args.server,
        token=args.token,
        verify_ssl=not args.no_verify_ssl
    )
    
    # Выполняем запрошенное действие
    try:
        if args.list_group:
            print("Получение списка групп...")
            groups = client.list_groups()
            print(f"\nНайдено групп: {len(groups)}\n")
            for group in groups:
                print(f"ID: {group.get('id')}, Имя: {group.get('name')}, Путь: {group.get('full_path')}")
        
        if args.list_repo:
            print("Получение списка репозиториев...")
            repos = client.list_repositories()
            print(f"\nНайдено репозиториев: {len(repos)}\n")
            for repo in repos:
                print(f"ID: {repo.get('id')}, Имя: {repo.get('name')}, URL: {repo.get('web_url')}")
        
        if args.backup:
            backup = GitBackup(client, Path(args.backup_dir))
            backup.backup()
    
    except Exception as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()

