"""Configuration package - contains universe management."""

# Re-export get_settings from the config module to avoid breaking existing imports
import sys
import os

# Import get_settings from lib.config module (not this package)
_parent_dir = os.path.dirname(os.path.dirname(__file__))
_config_module_path = os.path.join(_parent_dir, 'config.py')

# Use exec to load and expose get_settings
_globals = {}
with open(_config_module_path) as f:
    exec(f.read(), _globals)

get_settings = _globals['get_settings']

__all__ = ['get_settings']
