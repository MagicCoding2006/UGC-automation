"""Prepare the checkpoint cache, then run the local worker or CLI."""

import os
import pwd
import sys

from setup import prepare_weights


if __name__ == '__main__':
    if not sys.argv[1:]:
        raise SystemExit('Pass the worker or render command.')
    prepare_weights()
    if os.getenv('UGC_RUN_AS_STUDIO') == '1':
        studio = pwd.getpwnam('studio')
        os.environ['HOME'] = studio.pw_dir
        os.initgroups(studio.pw_name, studio.pw_gid)
        os.setgid(studio.pw_gid)
        os.setuid(studio.pw_uid)
    os.execvp(sys.argv[1], sys.argv[1:])
