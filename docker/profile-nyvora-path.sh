# shellcheck shell=sh
# Installed as /etc/profile.d/nyvora.sh. Debian's /etc/profile resets PATH for
# every login shell (`bash -l`, `docker exec <c> bash -l`, ssh, the terminal
# tool's background `bash -lic`), dropping the image's ENV PATH dirs, so bare
# `nyvora` exits 127 there. Put them back in the ENV PATH order; dirs a login
# PATH already lists keep their position.
__nyvora_dirs="/opt/nyvora/.venv/bin /opt/nyvora/bin"
# The nyvora user's ~/.local/bin (profile wrappers, pip --user, uv tool) lives on
# the nyvora-writable data volume: only non-root shells get it, after the venv bin.
[ "$(/usr/bin/id -u)" = 0 ] || __nyvora_dirs="/opt/data/.local/bin $__nyvora_dirs"
for __nyvora_p in $__nyvora_dirs; do
    case ":$PATH:" in
        *":$__nyvora_p:"*) ;;
        *) PATH="$__nyvora_p:$PATH" ;;
    esac
done
unset __nyvora_p __nyvora_dirs
export PATH
