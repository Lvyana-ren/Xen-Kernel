
from pathlib import Path
import os
import stat
import tempfile


PATCHES = {}
ORIGINALS = {}


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"{label}: expected exactly 1 match, found {count}"
        )
    return text.replace(old, new, 1)


def insert_before(text, marker, content, label):
    return replace_once(text, marker, content + marker, label)


def patch_function(text, start_marker, old, new, label):
    count = text.count(start_marker)
    if count != 1:
        raise RuntimeError(
            f"{label}: expected one function marker, found {count}"
        )

    start = text.index(start_marker)
    end = text.find("\n}", start)

    if end < 0:
        raise RuntimeError(f"{label}: function end not found")

    end += 2
    function = text[start:end]
    function = replace_once(function, old, new, label)

    return text[:start] + function + text[end:]


def read_source(path):
    p = Path(path)
    if not p.is_file():
        raise RuntimeError(f"Missing source file: {p}")
    original = p.read_bytes()
    ORIGINALS[p] = original
    return p, original.decode("utf-8")


def write_source(path, text):
    # Keep staged patches keyed by Path objects for commit and rollback.
    p = Path(path)
    PATCHES[p] = text
    print(f"Staged patch for {p}")


def commit_patches():
    if not PATCHES:
        raise RuntimeError("No source patches were staged")

    temporary = {}
    replaced = []
    try:
        # Preflight all targets before creating or replacing anything.
        for path, expected in ORIGINALS.items():
            if not path.is_file() or path.read_bytes() != expected:
                raise RuntimeError(f"Source changed during patch preparation: {path}")

        # Prepare complete replacement files beside their destinations.
        for path, text in PATCHES.items():
            mode = stat.S_IMODE(path.stat().st_mode)
            fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.xen-", dir=str(path.parent))
            temporary[path] = Path(tmp_name)
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(tmp_name, mode)

        # Replace one by one; retain original bytes for rollback on failure.
        for path, tmp_path in temporary.items():
            os.replace(tmp_path, path)
            replaced.append(path)

        print(f"Committed {len(replaced)} manual-hook source patches.")
    except Exception:
        for path in reversed(replaced):
            fd, rollback_name = tempfile.mkstemp(prefix=f".{path.name}.rollback-", dir=str(path.parent))
            with os.fdopen(fd, "wb") as stream:
                stream.write(ORIGINALS[path])
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(rollback_name, stat.S_IMODE(path.stat().st_mode))
            os.replace(rollback_name, path)
        raise
    finally:
        for tmp_path in temporary.values():
            try:
                tmp_path.unlink()
            except FileNotFoundError:
                pass


def patch_exec():
    p, text = read_source("fs/exec.c")

    if "ksu_handle_execveat" in text:
        raise RuntimeError(
            "execve hook already exists in fs/exec.c"
        )

    declaration = (
        "#if defined(CONFIG_KSU)\n"
        "__attribute__((hot))\n"
        "extern int ksu_handle_execveat(int *fd, "
        "struct filename **filename_ptr,\n"
        "\t\t\t\tvoid *argv, void *envp, int *flags);\n"
        "#endif\n"
    )

    text = insert_before(
        text,
        "int do_execve(struct filename *filename,\n",
        declaration,
        "execve declaration",
    )

    hook = (
        "#if defined(CONFIG_KSU)\n"
        "\tksu_handle_execveat((int *)AT_FDCWD, "
        "&filename, &argv, &envp, 0);\n"
        "#endif\n"
    )

    native_old = (
        "\treturn do_execveat_common("
        "AT_FDCWD, filename, argv, envp, 0);"
    )

    native_new = hook + native_old

    text = patch_function(
        text,
        "int do_execve(struct filename *filename,",
        native_old,
        native_new,
        "native execve hook",
    )

    compat_old = (
        "\treturn do_execveat_common("
        "AT_FDCWD, filename, argv, envp, 0);"
    )

    compat_new = hook + compat_old

    text = patch_function(
        text,
        "static int compat_do_execve(struct filename *filename,",
        compat_old,
        compat_new,
        "compat execve hook",
    )

    # Android 17 Bionic may route execve through execveat(AT_FDCWD, ..., 0).
    # Hook the native and compat execveat wrappers as well, without hooking
    # do_execveat_common(), so execve and execveat are each handled exactly once.
    native_at_old = (
        "\treturn do_execveat_common(fd, filename, argv, envp, flags);"
    )
    native_at_new = (
        "\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);\n"
        + native_at_old
    )
    text = patch_function(
        text,
        "int do_execveat(int fd, struct filename *filename,",
        native_at_old,
        native_at_new,
        "native execveat hook",
    )

    compat_at_old = (
        "\treturn do_execveat_common(fd, filename, argv, envp, flags);"
    )
    compat_at_new = (
        "\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);\n"
        + compat_at_old
    )
    text = patch_function(
        text,
        "static int compat_do_execveat(int fd, struct filename *filename,",
        compat_at_old,
        compat_at_new,
        "compat execveat hook",
    )

    write_source(p, text)


def patch_open():
    p, text = read_source("fs/open.c")

    if "ksu_handle_faccessat" in text:
        raise RuntimeError(
            "faccessat hook already exists in fs/open.c"
        )

    declaration = (
        "#if defined(CONFIG_KSU)\n"
        "__attribute__((hot))\n"
        "extern int ksu_handle_faccessat(int *dfd, "
        "const char __user **filename_user,\n"
        "\t\t\t\tint *mode, int *flags);\n"
        "#endif\n"
    )

    text = insert_before(
        text,
        "SYSCALL_DEFINE3(faccessat,",
        declaration,
        "faccessat declaration",
    )

    start_marker = "SYSCALL_DEFINE3(faccessat,"
    end_marker = "SYSCALL_DEFINE2(access,"

    start = text.index(start_marker)
    end = text.find(end_marker, start)

    if end < 0:
        raise RuntimeError(
            "faccessat: end marker not found in fs/open.c"
        )

    function = text[start:end]
    marker = "if (mode & ~S_IRWXO)"

    if function.count(marker) != 1:
        raise RuntimeError(
            "faccessat: expected one mode check, found "
            f"{function.count(marker)}"
        )

    hook = (
        "#if defined(CONFIG_KSU)\n"
        "\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n"
        "#endif\n\t"
    )

    function = function.replace(marker, hook + marker, 1)
    text = text[:start] + function + text[end:]

    write_source(p, text)


def patch_read():
    p, text = read_source("fs/read_write.c")

    if "ksu_handle_sys_read" in text:
        raise RuntimeError(
            "read hook already exists in fs/read_write.c"
        )

    declaration = (
        "#if defined(CONFIG_KSU)\n"
        "extern bool ksu_vfs_read_hook __read_mostly;\n"
        "extern __attribute__((cold)) int ksu_handle_sys_read("
        "unsigned int fd, char __user **buf_ptr, size_t *count_ptr);\n"
        "#endif\n"
    )

    text = insert_before(
        text,
        "SYSCALL_DEFINE3(read,",
        declaration,
        "read hook declaration",
    )

    old = "\tssize_t ret = -EBADF;"

    new = (
        "\tssize_t ret = -EBADF;\n"
        "#if defined(CONFIG_KSU)\n"
        "\tif (unlikely(ksu_vfs_read_hook))\n"
        "\t\tksu_handle_sys_read(fd, &buf, &count);\n"
        "#endif"
    )

    text = patch_function(
        text,
        "SYSCALL_DEFINE3(read,",
        old,
        new,
        "read hook call",
    )

    write_source(p, text)


def patch_stat():
    p, text = read_source("fs/stat.c")

    if "ksu_handle_stat" in text:
        raise RuntimeError(
            "stat hook already exists in fs/stat.c"
        )

    declaration = (
        "#if defined(CONFIG_KSU)\n"
        "__attribute__((hot))\n"
        "extern int ksu_handle_stat(int *dfd, "
        "const char __user **filename_user, int *flags);\n"
        "#endif\n"
    )

    conditional = (
        "#if !defined(__ARCH_WANT_STAT64) || "
        "defined(__ARCH_WANT_SYS_NEWFSTATAT)\n"
    )

    text = insert_before(
        text,
        conditional,
        declaration,
        "stat hook declaration",
    )

    # Match only the native syscall, not COMPAT_SYSCALL_DEFINE4.
    native_marker = "\nSYSCALL_DEFINE4(newfstatat,"

    if text.count(native_marker) != 1:
        raise RuntimeError(
            "stat hook: expected one native newfstatat "
            f"marker, found {text.count(native_marker)}"
        )

    old = "\terror = vfs_fstatat(dfd, filename, &stat, flag);"

    new = (
        "#if defined(CONFIG_KSU)\n"
        "\tksu_handle_stat(&dfd, &filename, &flag);\n"
        "#endif\n"
        "\terror = vfs_fstatat(dfd, filename, &stat, flag);"
    )

    text = patch_function(
        text,
        native_marker,
        old,
        new,
        "stat hook call",
    )

    # Android 17 init may stat an already-open init.rc descriptor.
    # Match only the native syscall definition: this file also has a
    # COMPAT_SYSCALL_DEFINE2(newfstat), which made the generic marker ambiguous.
    stat_hook_decl = (
        "#if defined(CONFIG_KSU)\\n"
        "extern void ksu_handle_newfstat_ret(unsigned int *fd, "
        "struct stat __user **statbuf_ptr);\\n"
        "#if defined(__ARCH_WANT_STAT64) || defined(__ARCH_WANT_COMPAT_STAT64)\\n"
        "extern void ksu_handle_fstat64_ret(unsigned long *fd, "
        "struct stat64 __user **statbuf_ptr);\\n"
        "#endif\\n"
        "#endif\\n"
    )

    native_fstat_marker = (
        "SYSCALL_DEFINE2(newfstat, unsigned int, fd, "
        "struct stat __user *, statbuf)"
    )
    if "ksu_handle_newfstat_ret" not in text:
        if text.count(native_fstat_marker) != 1:
            raise RuntimeError(
                "native newfstat: expected one exact native syscall marker, "
                f"found {text.count(native_fstat_marker)}"
            )
        text = insert_before(
            text, native_fstat_marker, stat_hook_decl,
            "fstat return hook declarations",
        )
        text = patch_function(
            text, native_fstat_marker,
            "\\treturn error;",
            "#if defined(CONFIG_KSU)\\n"
            "\\tif (!error)\\n"
            "\\t\\tksu_handle_newfstat_ret(&fd, &statbuf);\\n"
            "#endif\\n"
            "\\treturn error;",
            "native newfstat return hook",
        )

        fstat64_marker = (
            "SYSCALL_DEFINE2(fstat64, unsigned long, fd, "
            "struct stat64 __user *, statbuf)"
        )
        if fstat64_marker in text:
            text = patch_function(
                text, fstat64_marker,
                "\\treturn error;",
                "#if defined(CONFIG_KSU)\\n"
                "\\tif (!error)\\n"
                "\\t\\tksu_handle_fstat64_ret(&fd, &statbuf);\\n"
                "#endif\\n"
                "\\treturn error;",
                "fstat64 return hook",
            )

    write_source(p, text)


def patch_reboot():
    p, text = read_source("kernel/reboot.c")

    if "ksu_handle_sys_reboot" in text:
        raise RuntimeError(
            "reboot hook already exists in kernel/reboot.c"
        )

    declaration = (
        "#if defined(CONFIG_KSU)\n"
        "extern int ksu_handle_sys_reboot("
        "int magic1, int magic2, unsigned int cmd, "
        "void __user **arg);\n"
        "#endif\n"
    )

    text = insert_before(
        text,
        "SYSCALL_DEFINE4(reboot,",
        declaration,
        "reboot hook declaration",
    )

    old = "\tint ret = 0;"

    new = (
        "\tint ret = 0;\n"
        "#if defined(CONFIG_KSU)\n"
        "\tksu_handle_sys_reboot(magic1, magic2, cmd, &arg);\n"
        "#endif"
    )

    text = patch_function(
        text,
        "SYSCALL_DEFINE4(reboot,",
        old,
        new,
        "reboot hook call",
    )

    write_source(p, text)


def main():
    patch_exec()
    patch_open()
    patch_read()
    patch_stat()
    patch_reboot()
    commit_patches()

    print("All Xen-Kernel manual hooks applied, including native/compat execveat.")


if __name__ == "__main__":
    main()