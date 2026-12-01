# shellcheck shell=sh
# Installed as /etc/profile.d/pracagent.sh. Debian's /etc/profile resets PATH for
# every login shell (`bash -l`, `docker exec <c> bash -l`, ssh, the terminal
# tool's background `bash -lic`), dropping the image's ENV PATH dirs, so bare
# `pracagent` exits 127 there. Put them back in the ENV PATH order; dirs a login
# PATH already lists keep their position.
for __pracagent_p in /opt/data/.local/bin /opt/pracagent/.venv/bin /opt/pracagent/bin; do
    case ":$PATH:" in
        *":$__pracagent_p:"*) ;;
        *) PATH="$__pracagent_p:$PATH" ;;
    esac
done
unset __pracagent_p
export PATH
