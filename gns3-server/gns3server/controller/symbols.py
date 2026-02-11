#!/usr/bin/env python
#
# Copyright (C) 2016 GNS3 Technologies Inc.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

import os
import aiohttp
import posixpath

from .symbol_themes import BUILTIN_SYMBOL_THEMES
from ..utils.get_resource import get_resource
from ..utils.picture import get_size
from ..config import Config

import logging
log = logging.getLogger(__name__)


class Symbols:
    """
    Manage GNS3 symbols
    """

    def __init__(self):

        try:
            self.list()
        except OSError:  # The error will be raised and forwarded later
            pass

        # Keep a cache of symbols size
        self._symbol_size_cache = {}
        self._current_theme = "Classic"
        self._themes = BUILTIN_SYMBOL_THEMES

    @property
    def theme(self):

        return self._current_theme

    @theme.setter
    def theme(self, theme):

        if not self._themes.get(theme):
            raise aiohttp.web.HTTPNotFound(text="Could not find symbol theme '{}'".format(theme))
        self._current_theme = theme

    def default_symbols(self):

        return BUILTIN_SYMBOL_THEMES

    def get_default_symbol(self, symbol, symbol_theme):

        theme = self._themes.get(symbol_theme, None)
        if not theme:
            raise aiohttp.web.HTTPNotFound(text="Could not find symbol theme '{}'".format(symbol_theme))
        symbol_path = theme.get(symbol)
        if symbol_path not in self._symbols_path:
            log.warning("Default symbol {} was not found".format(symbol_path))
            return None
        return symbol_path

    def list(self):

        self._symbols_path = {}
        symbols = []
        builtin_symbols_root = get_resource("symbols")
        if builtin_symbols_root:
            for root, _, files in os.walk(builtin_symbols_root):
                for filename in files:
                    if filename.startswith('.'):
                        continue
                    symbol_file = posixpath.normpath(os.path.relpath(os.path.join(root, filename), builtin_symbols_root)).replace('\\', '/')
                    theme = posixpath.dirname(symbol_file).replace('/', '-').capitalize()
                    if not theme:
                        continue
                    symbol_id = ':/symbols/' + symbol_file
                    symbols.append({'symbol_id': symbol_id,
                                    'filename': filename,
                                    'theme': theme,
                                    'builtin': True})
                    self._symbols_path[symbol_id] = os.path.join(root, filename)

        # Development fallback: in this monorepo setup, gns3server may not include packaged
        # built-in symbols. Load symbols from gns3-gui resources when key classic symbols are missing.
        if ":/symbols/classic/computer.svg" not in self._symbols_path:
            repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
            gui_resources = os.path.join(repo_root, "gns3-gui", "resources")
            fallback_sets = (
                ("classic_icons", "classic", "Classic"),
                ("charcoal_icons", "charcoal", "Charcoal"),
            )

            for source_dirname, theme_dirname, theme_label in fallback_sets:
                source_dir = os.path.join(gui_resources, source_dirname)
                if not os.path.isdir(source_dir):
                    continue
                for root, _, files in os.walk(source_dir):
                    for filename in files:
                        if filename.startswith('.'):
                            continue
                        source_path = os.path.join(root, filename)
                        themed_symbol_id = f":/symbols/{theme_dirname}/{filename}"
                        symbols.append({
                            'symbol_id': themed_symbol_id,
                            'filename': filename,
                            'theme': theme_label,
                            'builtin': True
                        })
                        self._symbols_path[themed_symbol_id] = source_path

                        # Alias classic theme symbols to legacy ids used by templates,
                        # e.g. :/symbols/ethernet_switch.svg
                        if theme_dirname == "classic":
                            legacy_symbol_id = f":/symbols/{filename}"
                            if legacy_symbol_id not in self._symbols_path:
                                symbols.append({
                                    'symbol_id': legacy_symbol_id,
                                    'filename': filename,
                                    'theme': theme_label,
                                    'builtin': True
                                })
                                self._symbols_path[legacy_symbol_id] = source_path

            # The gns3-gui icon set uses generic names (switch.svg, pc.svg, etc.) while
            # gns3-server templates expect device-specific symbol names. Add compatibility aliases.
            legacy_icon_aliases = {
                "computer.svg": "pc.svg",
                "ethernet_switch.svg": "switch.svg",
                "multilayer_switch.svg": "switch.svg",
                "hub.svg": "switch.svg",
                "frame_relay_switch.svg": "switch.svg",
                "atm_switch.svg": "switch.svg",
                "qemu_guest.svg": "pc.svg",
                "vpcs_guest.svg": "pc.svg",
                "docker_guest.svg": "pc.svg",
                "vbox_guest.svg": "pc.svg",
                "vmware_guest.svg": "pc.svg",
                "cloud.svg": "router.svg",
                "nat.svg": "router.svg",
            }

            for expected_name, available_name in legacy_icon_aliases.items():
                classic_source = self._symbols_path.get(f":/symbols/classic/{available_name}")
                if not classic_source:
                    continue
                expected_classic = f":/symbols/classic/{expected_name}"
                expected_legacy = f":/symbols/{expected_name}"

                if expected_classic not in self._symbols_path:
                    self._symbols_path[expected_classic] = classic_source
                    symbols.append({
                        'symbol_id': expected_classic,
                        'filename': expected_name,
                        'theme': "Classic",
                        'builtin': True
                    })

            # Higher-quality fallback: map common topology symbols to gns3-gui PNG node icons.
            gui_icons = os.path.join(gui_resources, "icons")
            gui_icon_aliases = {
                "computer.svg": "PC.png",
                "ethernet_switch.svg": "switch.png",
                "multilayer_switch.svg": "switch.png",
                "hub.svg": "switch.png",
                "frame_relay_switch.svg": "switch.png",
                "atm_switch.svg": "switch.png",
                "qemu_guest.svg": "PC.png",
                "vpcs_guest.svg": "PC.png",
                "docker_guest.svg": "docker.png",
                "vbox_guest.svg": "virtualbox.png",
                "vmware_guest.svg": "virtualbox.png",
                "cloud.svg": "router.png",
                "nat.svg": "router.png",
                "router.svg": "router.png",
            }
            for expected_name, icon_filename in gui_icon_aliases.items():
                icon_path = os.path.join(gui_icons, icon_filename)
                if not os.path.isfile(icon_path):
                    continue

                expected_classic = f":/symbols/classic/{expected_name}"
                expected_legacy = f":/symbols/{expected_name}"
                self._symbols_path[expected_classic] = icon_path
                self._symbols_path[expected_legacy] = icon_path

                if expected_legacy not in self._symbols_path:
                    self._symbols_path[expected_legacy] = classic_source
                    symbols.append({
                        'symbol_id': expected_legacy,
                        'filename': expected_name,
                        'theme': "Classic",
                        'builtin': True
                    })

        directory = self.symbols_path()
        if directory:
            for root, _, files in os.walk(directory):
                for filename in files:
                    if filename.startswith('.'):
                        continue
                    symbol_file = posixpath.normpath(os.path.relpath(os.path.join(root, filename), directory)).replace('\\', '/')
                    symbols.append({'symbol_id': symbol_file,
                                    'filename': filename,
                                    'builtin': False,
                                    'theme': "Custom symbols"})
                    self._symbols_path[symbol_file] = os.path.join(root, filename)
        symbols.sort(key=lambda x: x["theme"])
        return symbols

    def symbols_path(self):
        directory = os.path.expanduser(Config.instance().get_section_config("Server").get("symbols_path", "~/GNS3/symbols"))
        if directory:
            try:
                os.makedirs(directory, exist_ok=True)
            except OSError as e:
                log.error("Could not create symbol directory '{}': {}".format(directory, e))
                return None
        return directory

    def get_path(self, symbol_id):
        try:
            return self._symbols_path[symbol_id]
        except KeyError:
            try:
                self.list()
                return self._symbols_path[symbol_id]
            except (OSError, KeyError):
                # try to return a symbol with the same name from the classic theme
                symbol = self._symbols_path.get(":/symbols/classic/{}".format(os.path.basename(symbol_id)))
                if symbol:
                    return symbol
                else:
                    # return the default computer symbol
                    log.warning("Could not retrieve symbol '{}', returning default symbol...".format(symbol_id))
                    default_symbol = self._symbols_path.get(":/symbols/classic/computer.svg")
                    if default_symbol:
                        return default_symbol

                    # Last-resort fallback: if classic computer is missing, use any available symbol
                    # to avoid crashing node creation.
                    any_symbol = next(iter(self._symbols_path.values()), None)
                    if any_symbol:
                        return any_symbol

                    raise KeyError("No symbols are available in _symbols_path")

    def get_size(self, symbol_id):
        try:
            return self._symbol_size_cache[symbol_id]
        except KeyError:
            with open(self.get_path(symbol_id), "rb") as f:
                res = get_size(f.read())
            self._symbol_size_cache[symbol_id] = res
            return res
