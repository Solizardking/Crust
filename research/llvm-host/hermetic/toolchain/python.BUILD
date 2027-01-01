package(default_visibility = ["//visibility:public"])

exports_files(["bin/python3.12"])

filegroup(
    name = "stdlib",
    srcs = glob(
        ["lib/python3.12/**", "lib/libpython3.12.so*"],
        exclude = [
            "lib/python3.12/**/__pycache__/**",
            "lib/python3.12/ensurepip/**",
            "lib/python3.12/idlelib/**",
            "lib/python3.12/lib2to3/**",
            "lib/python3.12/pydoc_data/**",
            "lib/python3.12/site-packages/**",
            "lib/python3.12/test/**",
            "lib/python3.12/tkinter/**",
        ],
        allow_empty = True,
    ),
)
