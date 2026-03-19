# sidequest — project tasks
# Framework recipes imported from .pennyfarthing/justfile.pf

import '.pennyfarthing/justfile.pf'

root := justfile_directory()

default:
    @just --list

# Launch Discord bot (kills any existing instance first)
discord:
    pkill -f "sidequest.*--discord" || true
    sleep 1
    sidequest --discord
