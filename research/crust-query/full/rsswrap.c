/* Tiny launcher: fork+exec argv, wait4, report child's ru_maxrss (kB) and CPU to fd 3.
   Kept deliberately small so the inherited high-water RSS does not mask the child's own peak. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/wait.h>
#include <sys/resource.h>
int main(int argc, char **argv) {
    if (argc < 2) return 125;
    pid_t pid = fork();
    if (pid == 0) { execvp(argv[1], argv + 1); _exit(127); }
    int st; struct rusage ru;
    if (wait4(pid, &st, 0, &ru) < 0) return 126;
    dprintf(atoi(getenv("RSSWRAP_FD") ? getenv("RSSWRAP_FD") : "3"), "RSSKB=%ld CPU_US=%lld\n", ru.ru_maxrss,
        (long long)(ru.ru_utime.tv_sec + ru.ru_stime.tv_sec) * 1000000LL + ru.ru_utime.tv_usec + ru.ru_stime.tv_usec);
    if (WIFEXITED(st)) return WEXITSTATUS(st);
    if (WIFSIGNALED(st)) return 128 + WTERMSIG(st);
    return 125;
}
