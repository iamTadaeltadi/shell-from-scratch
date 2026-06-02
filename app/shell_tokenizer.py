def is_last(i,n):
    return  i == n-1

def tokenize(line):
    args = []
    curr = ""
    mode = "normal"
    i = 0
    n = len(line)

    while i < n:
        c = line[i]

        if mode == "normal":

            if c != ' ' and  c != '\\' and c != "'" and c != '"':
                curr += c
            elif (c == ' ' or is_last(i,n)):
                if curr:
                    args.append(curr)
                curr = ''
            elif c == "\\":
                if i +1 < n:
                    curr += line[i+1]
                currIndex = i + 1

                i = currIndex
                if i >= n or is_last(i,n):
                    args.append(curr)
                    curr = ''

            elif c == "'" :
                mode = "single"
            elif c == '"' :
                mode = "double"

        elif mode == "single":
            if c == "'" and is_last(i,n):
                if curr:
                    args.append(curr)
                    curr = ''

            elif c == "'":
                mode = 'normal'

            else:
                curr += c

        elif mode == "double":

            if c == "\\":
                if i +1 < n:
                    if  line[i+1] == '"' or line[i+1] == '\\' :
                        curr += line[i+1]
                    elif line[i+1] == "$":
                        curr += line[i+1]
                    elif line[i+1] == "`":
                        curr += line[i+1]
                    else:
                        curr += c
                        curr += line[i+1]
                    i +=1

            elif c == '"' and  is_last(i,n):
                if curr:
                    args.append(curr)
                    curr = ''

            elif c == '"' :
                mode = 'normal'
            else:
                curr += c



        if is_last(i,n) and curr:
            args.append(curr)

        i += 1

    return args


if __name__ == "__main__":
    tests = [
        (r"echo hello     world", ["echo", "hello", "world"]),
        (r"   echo   hi   ", ["echo", "hi"]),
        (r"", []),
        (r"     ", []),
        (r"echo", ["echo"]),

        (r"echo 'a  b'", ["echo", "a  b"]),
        (r"echo a'b'c", ["echo", "abc"]),
        (r"echo 'a''b'", ["echo", "ab"]),
        (r"echo 'shell     hello' 'script''example' test''world",
            ["echo", "shell     hello", "scriptexample", "testworld"]),
        (r"""echo 'say "hi"'""", ["echo", 'say "hi"']),

        (r"echo 'x\'", ["echo", "x\\"]),
        (r"echo 'a\b'", ["echo", "a\\b"]),
        (r"echo 'world\\nscript'", ["echo", "world\\\\nscript"]),
        (r"echo 'x\' 'y'", ["echo", "x\\", "y"]),
        (r"cat /tmp/pig/'no slash 97' /tmp/pig/'one slash \60' /tmp/pig/'two slashes \31\'",
            ["cat", "/tmp/pig/no slash 97", "/tmp/pig/one slash \\60", "/tmp/pig/two slashes \\31\\"]),

        (r'echo "a b" c', ["echo", "a b", "c"]),
        (r'echo "script  shell"  "test""hello"', ["echo", "script  shell", "testhello"]),
        (r'''echo "it's"''', ["echo", "it's"]),
        (r'''cat "/tmp/owl/f 32" "/tmp/owl/f   96" "/tmp/owl/f's52"''',
            ["cat", "/tmp/owl/f 32", "/tmp/owl/f   96", "/tmp/owl/f's52"]),

        (r'echo "a\"b"', ["echo", 'a"b']),
        (r'echo "a\\b"', ["echo", "a\\b"]),
        (r'echo "a\nb"', ["echo", "a\\nb"]),
        (r'''echo "a\'b"''', ["echo", "a\\'b"]),
        (r'echo "a\$b"', ["echo", "a$b"]),
        (r'echo "\"quoted\""', ["echo", '"quoted"']),

        (r"echo a\ b", ["echo", "a b"]),
        (r"echo a\ b c", ["echo", "a b", "c"]),
        (r"echo shell\ \ \ hello", ["echo", "shell   hello"]),
        (r"echo \'hi\'", ["echo", "'hi'"]),
        (r"echo \"hi\"", ["echo", '"hi"']),
        (r"echo \'\"hello\"\'", ["echo", "'\"hello\"'"]),
        (r"echo world\nscript", ["echo", "worldnscript"]),
        (r"echo a\\b", ["echo", "a\\b"]),
        (r"echo \a\b\c", ["echo", "abc"]),
        (r"cat /tmp/x/\_ignored_5 /tmp/x/ignore_\42 /tmp/x/just_one_\\_88",
            ["cat", "/tmp/x/_ignored_5", "/tmp/x/ignore_42", "/tmp/x/just_one_\\_88"]),

        (r"echo \'x\' 'y z'", ["echo", "'x'", "y z"]),
        (r'''echo \"x\" "y z"''', ["echo", '"x"', "y z"]),
        (r'''echo "a"'b'c''', ["echo", "abc"]),
        (r'''cat /tmp/'a b'/"c d"''', ["cat", "/tmp/a b/c d"]),
        (r"echo ab'c d'", ["echo", "abc d"]),

        (r"'my prog' arg", ["my prog", "arg"]),
        (r'''"exe with \"q\"" x''', ['exe with "q"', "x"]),
        (r"'exe  with  spaces' a b", ["exe  with  spaces", "a", "b"]),
    ]

    passed = 0
    for line, want in tests:
        got = tokenize(line)
        if got == want:
            passed += 1
            print("OK  ", line)
        else:
            print("FAIL", line)
            print("      want:", want)
            print("      got: ", got)
    print(f"\n{passed}/{len(tests)} passed")
