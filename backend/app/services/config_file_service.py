"""
Config File Service
配置文件服务 - 提供 YAML/TXT 文件的读写和备份功能
"""

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import yaml


class ConfigFileService:
    """配置文件服务类"""

    def __init__(self, config_dir: str = "config", backup_dir: str = "config/backups"):
        """
        初始化配置文件服务

        Args:
            config_dir: 配置文件根目录
            backup_dir: 备份目录
        """
        self.config_dir = Path(config_dir)
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        # 配置文件映射
        self.config_files = {
            "risk_rules": self.config_dir / "risk_rules.yaml",
            "cn_special_rules": self.config_dir / "cn_special_rules.yaml",
        }

        # Prompt文件映射
        self.prompt_files = {
            "bull_researcher": self.config_dir / "prompts" / "bull_researcher.txt",
            "bear_researcher": self.config_dir / "prompts" / "bear_researcher.txt",
            "financial_cot": self.config_dir / "prompts" / "financial_cot.txt",
        }

    def read_yaml(self, file_type: str) -> dict[str, Any]:
        """
        读取 YAML 配置文件

        Args:
            file_type: 配置文件类型 ("risk_rules" | "cn_special_rules")

        Returns:
            配置字典

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 无效的文件类型
        """
        if file_type not in self.config_files:
            raise ValueError(f"Unknown config file type: {file_type}")

        file_path = self.config_files[file_type]
        if not file_path.exists():
            raise FileNotFoundError(f"Config file not found: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def read_prompt(self, prompt_name: str) -> str:
        """
        读取 Prompt 模板文件

        Args:
            prompt_name: Prompt名称 ("bull_researcher" | "bear_researcher" | "financial_cot")

        Returns:
            Prompt内容

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 无效的Prompt名称
        """
        if prompt_name not in self.prompt_files:
            raise ValueError(f"Unknown prompt name: {prompt_name}")

        file_path = self.prompt_files[prompt_name]
        if not file_path.exists():
            raise FileNotFoundError(f"Prompt file not found: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    def write_yaml(
        self,
        file_type: str,
        content: dict[str, Any],
        create_backup: bool = True,
    ) -> str:
        """
        写入 YAML 配置文件

        Args:
            file_type: 配置文件类型
            content: 新的配置内容
            create_backup: 是否创建备份

        Returns:
            备份文件路径（如果创建了备份）或空字符串

        Raises:
            ValueError: 无效的文件类型
        """
        if file_type not in self.config_files:
            raise ValueError(f"Unknown config file type: {file_type}")

        file_path = self.config_files[file_type]
        backup_path = ""

        # 创建备份
        if create_backup and file_path.exists():
            backup_path = self._create_backup(file_path, file_type)

        # 写入新内容
        with open(file_path, "w", encoding="utf-8") as f:
            yaml.dump(content, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

        return backup_path

    def write_prompt(
        self,
        prompt_name: str,
        content: str,
        create_backup: bool = True,
    ) -> str:
        """
        写入 Prompt 模板文件

        Args:
            prompt_name: Prompt名称
            content: 新的Prompt内容
            create_backup: 是否创建备份

        Returns:
            备份文件路径（如果创建了备份）或空字符串

        Raises:
            ValueError: 无效的Prompt名称
        """
        if prompt_name not in self.prompt_files:
            raise ValueError(f"Unknown prompt name: {prompt_name}")

        file_path = self.prompt_files[prompt_name]
        backup_path = ""

        # 创建备份
        if create_backup and file_path.exists():
            backup_path = self._create_backup(file_path, prompt_name)

        # 确保目录存在
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # 写入新内容
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return backup_path

    def _create_backup(self, file_path: Path, name: str) -> str:
        """
        创建文件备份

        Args:
            file_path: 原文件路径
            name: 备份文件名前缀

        Returns:
            备份文件路径
        """
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        suffix = file_path.suffix
        backup_name = f"{name}_{timestamp}{suffix}"
        backup_path = self.backup_dir / backup_name

        shutil.copy2(file_path, backup_path)
        return str(backup_path)

    def update_yaml_path(
        self,
        file_type: str,
        path: str,
        value: Any,
        create_backup: bool = True,
    ) -> str:
        """
        更新 YAML 文件中的特定路径

        Args:
            file_type: 配置文件类型
            path: 配置路径 (e.g., "position.single_stock_max_ratio")
            value: 新值
            create_backup: 是否创建备份

        Returns:
            备份文件路径

        Example:
            >>> service.update_yaml_path("risk_rules", "position.single_stock_max_ratio", 0.25)
        """
        content = self.read_yaml(file_type)

        # 解析路径并更新值
        keys = path.split(".")
        current = content
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[keys[-1]] = value

        return self.write_yaml(file_type, content, create_backup)

    def get_yaml_path(self, file_type: str, path: str) -> Any:
        """
        获取 YAML 文件中特定路径的值

        Args:
            file_type: 配置文件类型
            path: 配置路径 (e.g., "position.single_stock_max_ratio")

        Returns:
            路径对应的值

        Raises:
            KeyError: 路径不存在
        """
        content = self.read_yaml(file_type)
        keys = path.split(".")
        current = content
        for key in keys:
            if key not in current:
                raise KeyError(f"Path not found: {path}")
            current = current[key]
        return current

    def list_backups(self, name_filter: Optional[str] = None) -> list[dict[str, Any]]:
        """
        列出所有备份文件

        Args:
            name_filter: 可选的名称过滤器

        Returns:
            备份文件信息列表
        """
        backups = []
        for backup_file in self.backup_dir.iterdir():
            if backup_file.is_file() and backup_file.name != ".gitkeep":
                if name_filter is None or name_filter in backup_file.name:
                    stat = backup_file.stat()
                    backups.append({
                        "name": backup_file.name,
                        "path": str(backup_file),
                        "size": stat.st_size,
                        "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    })
        return sorted(backups, key=lambda x: x["created_at"], reverse=True)

    def restore_backup(self, backup_path: str) -> None:
        """
        从备份恢复配置文件

        Args:
            backup_path: 备份文件路径

        Raises:
            FileNotFoundError: 备份文件不存在
            ValueError: 无法确定目标文件
        """
        backup_file = Path(backup_path)
        if not backup_file.exists():
            raise FileNotFoundError(f"Backup file not found: {backup_path}")

        # 从备份文件名确定目标文件
        name = backup_file.name
        target_path = None

        for file_type, path in self.config_files.items():
            if name.startswith(file_type):
                target_path = path
                break

        if target_path is None:
            for prompt_name, path in self.prompt_files.items():
                if name.startswith(prompt_name):
                    target_path = path
                    break

        if target_path is None:
            raise ValueError(f"Cannot determine target file for backup: {backup_path}")

        shutil.copy2(backup_file, target_path)

    def generate_diff(
        self,
        file_type: str,
        old_content: dict[str, Any] | str,
        new_content: dict[str, Any] | str,
    ) -> str:
        """
        生成配置变更的 diff 展示

        Args:
            file_type: 文件类型
            old_content: 旧内容
            new_content: 新内容

        Returns:
            人类可读的 diff 字符串
        """
        if isinstance(old_content, dict) and isinstance(new_content, dict):
            return self._dict_diff(old_content, new_content)
        else:
            return self._text_diff(str(old_content), str(new_content))

    def _dict_diff(
        self,
        old: dict[str, Any],
        new: dict[str, Any],
        prefix: str = "",
    ) -> str:
        """生成字典的 diff"""
        lines = []
        all_keys = set(old.keys()) | set(new.keys())

        for key in sorted(all_keys):
            path = f"{prefix}.{key}" if prefix else key
            old_val = old.get(key)
            new_val = new.get(key)

            if old_val == new_val:
                continue

            if key not in old:
                lines.append(f"+ {path}: {new_val}")
            elif key not in new:
                lines.append(f"- {path}: {old_val}")
            elif isinstance(old_val, dict) and isinstance(new_val, dict):
                sub_diff = self._dict_diff(old_val, new_val, path)
                if sub_diff:
                    lines.append(sub_diff)
            else:
                lines.append(f"  {path}:")
                lines.append(f"    - {old_val}")
                lines.append(f"    + {new_val}")

        return "\n".join(lines)

    def _text_diff(self, old: str, new: str) -> str:
        """生成文本的简单 diff"""
        old_lines = old.splitlines()
        new_lines = new.splitlines()

        lines = []
        max_lines = max(len(old_lines), len(new_lines))

        for i in range(max_lines):
            old_line = old_lines[i] if i < len(old_lines) else ""
            new_line = new_lines[i] if i < len(new_lines) else ""

            if old_line != new_line:
                if old_line:
                    lines.append(f"- L{i + 1}: {old_line}")
                if new_line:
                    lines.append(f"+ L{i + 1}: {new_line}")

        return "\n".join(lines) if lines else "(no changes)"


# 单例实例
_config_service: Optional[ConfigFileService] = None


def get_config_service(
    config_dir: str = "config",
    backup_dir: str = "config/backups",
) -> ConfigFileService:
    """获取配置文件服务单例"""
    global _config_service
    if _config_service is None:
        _config_service = ConfigFileService(config_dir, backup_dir)
    return _config_service
