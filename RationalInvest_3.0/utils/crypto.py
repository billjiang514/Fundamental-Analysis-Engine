"""RationalInvest 凭证管理 - v2.0"""

import os
import json
import base64
from pathlib import Path
from typing import Optional

class CredentialManager:
    KEY_TYPES = {'FMP': 'FMP_API_KEY', 'FRED': 'FRED_API_KEY', 'CLAUDE': 'ANTHROPIC_API_KEY'}
    
    def __init__(self):
        self._config_dir = Path.home() / ".rational_invest"
        self._config_dir.mkdir(exist_ok=True)
        self._creds_file = self._config_dir / "credentials.json"
        self._creds = self._load()
    
    def _load(self) -> dict:
        try:
            if self._creds_file.exists():
                with open(self._creds_file, 'r') as f:
                    return json.load(f)
        except:
            pass
        return {}
    
    def _save(self):
        try:
            with open(self._creds_file, 'w') as f:
                json.dump(self._creds, f, indent=2)
        except:
            pass
    
    def get_key(self, name: str) -> Optional[str]:
        env_var = self.KEY_TYPES.get(name, f'{name}_API_KEY')
        env_key = os.environ.get(env_var)
        if env_key:
            return env_key
        encoded = self._creds.get(name)
        if encoded:
            try:
                return base64.b64decode(encoded.encode()).decode()
            except:
                return encoded
        return None
    
    def set_key(self, name: str, value: str):
        if not value:
            return
        encoded = base64.b64encode(value.encode()).decode()
        self._creds[name] = encoded
        self._save()
    
    def has_key(self, name: str) -> bool:
        return self.get_key(name) is not None

def get_credential_manager() -> CredentialManager:
    return CredentialManager()
