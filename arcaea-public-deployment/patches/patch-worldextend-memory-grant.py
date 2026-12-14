#!/usr/bin/env python3
"""Configure a one-purchase World Extend flow with 9000 starting memories."""

from __future__ import annotations

import argparse
from pathlib import Path


PATCHED_CONSTANT = (
    "    FREE_PACK_NAME = 'base'\n"
    "    FREE_PACK_NAMES = ('base', 'extend', 'extend_2', 'extend_3', 'extend_4')\n"
)
CLEAN_CONSTANT = "    FREE_PACK_NAME = 'base'\n"
PATCHED_DOWNLOAD = (
    "        free_pack_names = getattr(\n"
    "            Constant, 'FREE_PACK_NAMES', {Constant.FREE_PACK_NAME})\n"
    "        if song['set'] in free_pack_names:\n"
)
CLEAN_DOWNLOAD = "        if Constant.FREE_PACK_NAME == song['set']:\n"

OLD_DOWNLOAD_IMPORTS = (
    "import os\n"
    "from functools import lru_cache\n"
    "from json import loads\n"
    "from time import time\n"
)
NEW_DOWNLOAD_IMPORTS = (
    "import os\n"
    "from functools import lru_cache\n"
    "from json import loads\n"
    "from time import time\n"
    "from urllib.parse import quote\n"
)
PATCHED_DOWNLOAD_URL = (
    "    @property\n"
    "    def url(self) -> str:\n"
    "        '''生成下载链接'''\n"
    "        if self.token is None:\n"
    "            self.generate_token()\n"
    "            # self.insert_download_token() # 循环插入速度慢，改为executemany\n"
    "        if Constant.DOWNLOAD_LINK_PREFIX:\n"
    "            prefix = Constant.DOWNLOAD_LINK_PREFIX\n"
    "            if prefix[-1] != '/':\n"
    "                prefix += '/'\n"
    "            return f'{prefix}{self.song_id}/{self.file_name}?t={self.token}'\n"
    "        return url_for('download', file_path=f'{self.song_id}/{self.file_name}', t=self.token, _external=True)\n"
)
CLEAN_DOWNLOAD_URL = (
    "    @property\n"
    "    def url(self) -> str:\n"
    "        '''生成下载链接'''\n"
    "        if self.token is None:\n"
    "            self.generate_token()\n"
    "            # self.insert_download_token() # 循环插入速度慢，改为executemany\n"
    "        file_path = (\n"
    "            f'{quote(self.song_id, safe=\"\")}/'\n"
    "            f'{quote(self.file_name, safe=\"\")}'\n"
    "        )\n"
    "        if Constant.DOWNLOAD_LINK_PREFIX:\n"
    "            prefix = Constant.DOWNLOAD_LINK_PREFIX\n"
    "            if prefix[-1] != '/':\n"
    "                prefix += '/'\n"
    "            return f'{prefix}{file_path}?t={self.token}'\n"
    "        return url_for('download', file_path=file_path, t=self.token, _external=True)\n"
)
OLD_DOWNLOAD_FLAG = (
    "            x.url_flag = json.loads(request.args.get('url', 'true'))\n"
)
NEW_DOWNLOAD_FLAG = (
    "            requested_url_flag = json.loads(\n"
    "                request.args.get('url', 'true'))\n"
    "            # The stock client can reuse the aggregate download entry directly.\n"
    "            # Always include per-song URLs so a song card never receives a null\n"
    "            # URL when it is pressed after the initial aggregate response.\n"
    "            x.url_flag = True\n"
)

# These two changes were used by the abandoned automatic-ownership approach.
# Revert them so packs remain visible as purchasable with memories.
PATCHED_USER_PACKS = (
    "    @property\n"
    "    def packs(self) -> list:\n"
    "        if self.__packs is None:\n"
    "            x = UserItemList(self.c, self).select_from_type('pack')\n"
    "            self.__packs = [i.item_id for i in x.items]\n"
    "            free_pack_names = getattr(\n"
    "                Constant, 'FREE_PACK_NAMES', {Constant.FREE_PACK_NAME})\n"
    "            for pack_id in free_pack_names:\n"
    "                if pack_id not in self.__packs:\n"
    "                    self.__packs.append(pack_id)\n"
    "\n"
    "        return self.__packs\n"
)
CLEAN_USER_PACKS = (
    "    @property\n"
    "    def packs(self) -> list:\n"
    "        if self.__packs is None:\n"
    "            x = UserItemList(self.c, self).select_from_type('pack')\n"
    "            self.__packs = [i.item_id for i in x.items]\n"
    "\n"
    "        return self.__packs\n"
)
PATCHED_PURCHASE = (
    "        x = PurchaseList(c, UserOnline(c, user_id)\n"
    "                         ).select_from_type('pack')\n"
    "        free_pack_names = set(getattr(\n"
    "            Constant, 'FREE_PACK_NAMES', {Constant.FREE_PACK_NAME}))\n"
    "        x.purchases = [\n"
    "            purchase for purchase in x.purchases\n"
    "            if purchase.purchase_name not in free_pack_names\n"
    "        ]\n"
    "        return success_return(x.to_dict_list())\n"
)
CLEAN_PURCHASE = (
    "        x = PurchaseList(c, UserOnline(c, user_id)\n"
    "                         ).select_from_type('pack')\n"
    "        return success_return(x.to_dict_list())\n"
)

OLD_DEFAULT = "    DEFAULT_MEMORIES = 0\n"
NEW_DEFAULT = "    DEFAULT_MEMORIES = 9000\n"
OLD_DOWNLOAD_PREFIX = "    DOWNLOAD_LINK_PREFIX = ''  # http(s)://host(:port)/download/\n"
NEW_DOWNLOAD_PREFIX = (
    "    DOWNLOAD_LINK_PREFIX = "
    "'https://arcaea.bantmetor.com/download/'  "
    "# public file-download endpoint\n"
)
OLD_EXAMPLE_DOWNLOAD_PREFIX = (
    "    DOWNLOAD_LINK_PREFIX = ''  # http://***.com/download/\n"
)
NEW_EXAMPLE_DOWNLOAD_PREFIX = (
    "    DOWNLOAD_LINK_PREFIX = 'https://arcaea.bantmetor.com/download/'\n"
)


def replace(path: Path, old: str, new: str) -> bool:
    content = path.read_text(encoding="utf-8")
    if old not in content:
        return False
    path.write_text(content.replace(old, new, 1), encoding="utf-8")
    return True


def set_default_memories(path: Path) -> bool:
    content = path.read_text(encoding="utf-8")
    if NEW_DEFAULT in content:
        return False
    if OLD_DEFAULT not in content:
        raise RuntimeError(f"Expected DEFAULT_MEMORIES setting not found: {path}")
    path.write_text(content.replace(OLD_DEFAULT, NEW_DEFAULT, 1), encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "source_root",
        type=Path,
        help="Arcaea-server checkout root containing core/constant.py",
    )
    args = parser.parse_args()
    source_root = args.source_root.resolve()

    constant_path = source_root / "core" / "constant.py"
    download_path = source_root / "core" / "download.py"
    user_path = source_root / "core" / "user.py"
    purchase_path = source_root / "server" / "purchase.py"
    server_others_path = source_root / "server" / "others.py"
    config_path = source_root / "core" / "config_manager.py"
    example_config_path = source_root / "config.example.py"
    for path in (
        constant_path,
        download_path,
        user_path,
        purchase_path,
        server_others_path,
        config_path,
        example_config_path,
    ):
        if not path.is_file():
            raise FileNotFoundError(path)

    restored_constant = replace(
        constant_path, PATCHED_CONSTANT, CLEAN_CONSTANT
    )
    restored_download = replace(
        download_path, PATCHED_DOWNLOAD, CLEAN_DOWNLOAD
    )
    if NEW_DOWNLOAD_IMPORTS not in download_path.read_text(encoding="utf-8"):
        replace(download_path, OLD_DOWNLOAD_IMPORTS, NEW_DOWNLOAD_IMPORTS)
    encoded_download = replace(
        download_path, PATCHED_DOWNLOAD_URL, CLEAN_DOWNLOAD_URL
    )
    restored_download_flag = replace(
        server_others_path, NEW_DOWNLOAD_FLAG, OLD_DOWNLOAD_FLAG
    )

    restored_user = replace(user_path, PATCHED_USER_PACKS, CLEAN_USER_PACKS)
    restored_purchase = replace(purchase_path, PATCHED_PURCHASE, CLEAN_PURCHASE)
    changed_config = set_default_memories(config_path)
    changed_example = set_default_memories(example_config_path)
    changed_download_prefix = replace(
        config_path, OLD_DOWNLOAD_PREFIX, NEW_DOWNLOAD_PREFIX
    )
    changed_example_download_prefix = replace(
        example_config_path,
        OLD_EXAMPLE_DOWNLOAD_PREFIX,
        NEW_EXAMPLE_DOWNLOAD_PREFIX,
    )

    print(
        f"World Extend 9000-memory configuration applied to {source_root} "
        f"(default_config={changed_config}, default_example={changed_example}, "
        f"restored_constant={restored_constant}, "
        f"restored_download={restored_download}, "
        f"encoded_download={encoded_download}, "
        f"restored_download_flag={restored_download_flag}, "
        f"download_prefix_config={changed_download_prefix}, "
        f"download_prefix_example={changed_example_download_prefix}, "
        f"restored_user={restored_user}, "
        f"restored_purchase={restored_purchase})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
