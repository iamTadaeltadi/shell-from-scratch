import subprocess
import os
import sys
from app.shell_tokenizer import tokenize
import readline
from collections import defaultdict



def showJobs(stack, main=True):
    keys = sorted(stack.keys())
    n =   keys[-1] if keys else 0
    v = keys[-2] if len(keys) > 1 else 0
    indexToRemove = []
    for i in stack:
        sign = ''
        if i ==n:
            sign = '+'
        elif i  ==  v:
            sign = '-'
        else:
            sign = ''

        status = "Running" if stack[i][0][0].poll() is None else "Done"

        if status == "Done":
            print(str([i]) + f'{sign}  ' + status + '                  ' +  " ".join(stack[i][0][1][0:-1]))
            indexToRemove.append(i)
        elif main:
            print(str([i]) + f'{sign}  ' + status + '                  ' +  " ".join(stack[i][0][1]))
    for i in range(len(indexToRemove)):
        del stack[indexToRemove[i]]


def completeFun(text, state):
    words = ['echo', "exit"]
    paths = (os.environ.get("PATH", "").split(os.pathsep))
    curr = os.curdir

    if '/' in text:
        curr = text

    if os.path.isdir(curr):
        paths.append(curr)

    ta = ''
    if not text.strip():
        curPahts = os.listdir(".")
        if len(curPahts) ==1 :
            ta = curPahts[0] + "/"
            if state == 0:
                return ta
            return None

    x = "/".join(text.split("/")[0:-1])

    if os.path.isdir(text):
        for i in os.listdir(text):
            words.append(text  + i)
    elif os.path.isdir(x):
         for i in os.listdir(x):
            words.append(x+ i)

    for dir in range(len(paths)):
        if os.path.isdir(paths[dir]):
            for i in os.listdir(paths[dir]):
                words.append(i)

    for i  in range(len(words)):
        if not os.path.isdir(words[i]):
            words[i] += ' '
        if  os.path.isdir(words[i]) and words[i][-1] != '/':
            words[i] += '/'


    matches = []
    for word in words:
        if word.startswith(text):
            matches.append(word)

    if state < len(matches):
        return matches[state]

    return None


readline.set_completer(completeFun)
readline.set_completer_delims(" \t\n")
if readline.__doc__ and "libedit" in readline.__doc__:
    readline.parse_and_bind("bind ^I rl_complete")
else:
    readline.parse_and_bind("tab: complete")

stack = defaultdict(list)
history = []
lastHistoryIndex = 0
HISTFILE = os.environ.get("HISTFILE")
if HISTFILE and os.path.isfile(HISTFILE):
    with open(HISTFILE, "r") as f:
        j =0
        for line in f:
            line = line.strip()
            if line:
                j+=1
                history.append(line)

        lastHistoryIndex = j


while True:
    try:
        userInput = input("$ ")
    except EOFError:
        break


    envpaths = os.environ.get("PATH", "")
    pathArr = envpaths.split(os.pathsep)
    ta = tokenize(userInput)
    newTa = []

    history.append(userInput)

    if not ta:
       continue
    indexToRemove  = set()
    nxt = ''
    err = ''
    errAppend = ''


    if len(ta) == 1 and ta[0] == 'exit' and HISTFILE :
        with open(HISTFILE, "a") as f:
            for i in range(lastHistoryIndex,len(history)):
                f.write(history[i] + "\n")
            lastHistoryIndex = len(history)
    if len(ta) == 2 and ta[0] == 'declare' and  '=' in ta[1]:
            indexx = ta[1].index("=")
            var = ta[1][0:indexx]
            val  = ta[1][indexx+1:]
            if (var and var[0].isdigit()) or '-' in var:
                print(f"declare: `{var}={val}': not a valid identifier")
                continue
            os.environ[var] = val
            continue

    if len(ta) == 3 and ta[0] == 'declare' and  ta[1] == '-p':
        anyEnvVar = True if ta[2] in os.environ.keys() else False
        if not anyEnvVar:
            print(f"declare: {ta[2]}: not found")
        else:
            print(f'declare -- {ta[2]}="{os.environ.get(ta[2])}"')
        continue


    for i in range(1,len(ta)):
        if ta[i] == '1>' or ta[i] == '>' or ta[i] == '2>' or ta[i] == '>>' or ta[i] == '1>>' or ta[i] == '2>>':
            append = True if ta[i] == '1>>' or  ta[i] == '>>'  else False
            err = True if ta[i] == '2>' or   ta[i] == '2>>' '' else False
            errAppend =  True if ta[i] == '2>>' else False
            indexToRemove.add(i)
            nxt =  ta[i+1] if i + 1 < len(ta) else ''
            if nxt:
                indexToRemove.add(i+1)

    for i in range(len(ta)):
        if i not in indexToRemove:
            newTa.append(ta[i])

    orginalTa = ta
    ta = newTa
    isBackProcess = False

    if ta[0] == 'history':
        n = len(history)
        if len(ta) > 1 and ta[1].isdigit():
            x = int(ta[1])
            for i in range(max(n-x,0),n):
                print(f"    {i +1} {history[i]}")
        elif len(ta)  > 1 and ta[1] == '-r':
            with open(ta[2], "r") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        history.append(line)
        elif len(ta)  > 1 and ta[1] == '-w':
             with open(ta[2], "w") as f:
                for i in history:
                    f.write(i + "\n")
                lastHistoryIndex = len(history)
        elif len(ta)  > 1 and ta[1] == '-a':
            with open(ta[2], "a") as f:
                for i in range(lastHistoryIndex, len(history)):
                    f.write(history[i] + "\n")
                lastHistoryIndex = len(history)

        else:
            for i in range(n):
                print(f"    {i +1} {history[i]}")
        continue


    if ta[-1] == "&":
        isBackProcess = True
        ta.pop()

    if "|" in ta:

        piplineIndex = [i for i in range(len(ta)) if ta[i] =='|']

        commands = []

        for i in (range(len(piplineIndex))):

            if i == 0:
                commands.append(ta[0:piplineIndex[i]])
            if i != 0:
                commands.append(ta[piplineIndex[i-1]+1:piplineIndex[i]])
            if i == len(piplineIndex)-1:
                commands.append(ta[piplineIndex[i] +1:])


        prev = None


        for i in range(len(commands)):

            r, w = os.pipe()
            if os.fork() == 0:
                if i != len(commands) -1:
                    os.dup2(w,1)
                if prev:
                    os.dup2(prev,0)
                    os.close(prev)

                os.close(w)

                if commands[i][0] == 'echo':
                    print(" ".join(commands[i][1:]))
                elif commands[i][0] == 'type' and  (commands[i][1] == "echo" or commands[i][1] == "exit" or commands[i][1] == "type" or   commands[i][1] == "pwd" or commands[i][1] == 'jobs' or commands[i][1] == 'history'):
                    print(f"{commands[i][1]} is a shell builtin")
                else:
                    for dir in range(len(pathArr)):
                        file = os.path.join(pathArr[dir], commands[i][0])
                        if os.path.isfile(file) and os.access(file, os.X_OK):
                            subprocess.run(commands[i], executable=file)
                            break
                sys.stdout.flush()
                os._exit(0)

            if i == len(commands) -1:
                os.close(r)
            if prev:
                os.close(prev)
            prev = r
            os.close(w)

        for i in range(len(commands)):
            os.wait()

        continue

    if ta[0] == "echo":
        if nxt and not err:
            if not append:
                with open(nxt, "w") as f:
                    f.write(" ".join(ta[1:]) + "\n")
            else:
                with open(nxt, "a") as f:
                    f.write(" ".join(ta[1:]) + "\n")
            continue
        elif err and nxt:
            with open(nxt, "w"):
                pass

        print(" ".join(ta[1:]))
    elif len(ta)  > 1  and ta[0] == "cd":
        userPromtForCdCommand =  ta[1].split("/") if len(ta) > 1 else []

        for i in range(len(userPromtForCdCommand)):
            if userPromtForCdCommand[i] == ".":
                userPromtForCdCommand[i] = os.path.curdir
            elif userPromtForCdCommand[i] == "../":
                 userPromtForCdCommand[i] = os.path.pardir
            elif userPromtForCdCommand[i] == "~":
                 userPromtForCdCommand[i] = os.path.expanduser("~")

        goalpath =  "/".join(userPromtForCdCommand)

        if  not os.path.isdir(goalpath):
            print(f"cd: {ta[1]}: No such file or directory")

        else:
            os.chdir(goalpath)

    elif ta[0] == "pwd":
        currentpath = os.getcwd()
        print(currentpath)

    elif ta[0] == "exit":
        break

    elif len(ta) == 1 and ta[0] == 'jobs':
        showJobs(stack)



    elif len(ta) > 1 and ta[0] == "type" and (ta[1] == "echo" or ta[1] == "exit" or ta[1] == "type" or   ta[1] == "pwd" or ta[1] == 'jobs' or ta[1] == 'history' or ta[1] == "declare"):
        print(f"{ta[1]} is a shell builtin")
    elif ta[0] == "type" and len(ta) > 1 :
        for directory in pathArr:

            x = os.path.join(directory, ta[1])
            if os.path.isfile(x) and os.access(x, os.X_OK):
                print(f"{ta[1]} is {x}")
                break
        else:
            print(f"{ta[1]}: not found")

    else:

        for directory in pathArr:

            xx = os.path.join(directory, ta[0])
            if os.path.isfile(xx) and os.access(xx, os.X_OK):
                    if nxt and not err:
                        if not append:
                            with open(nxt, "w") as f:
                                if isBackProcess:
                                    xx = max(stack.keys(), default=0) + 1
                                    back = subprocess.Popen(ta, executable=xx, stdout=f)
                                    stack[xx].append([back, orginalTa])
                                    print([xx], back.pid)
                                else:
                                    subprocess.run(ta, executable=xx, stdout=f)

                        else:
                            with open(nxt, "a") as f:
                                if isBackProcess:
                                    xx =  max(stack.keys(), default = 0) + 1
                                    back =subprocess.Popen(ta, executable=xx, stdout=f)
                                    stack[xx].append([back, orginalTa])
                                    print([xx], back.pid)
                                else:
                                    subprocess.run(ta, executable=xx, stdout=f)



                    elif err and nxt:
                        if not errAppend:
                            with open(nxt, "w") as f:
                                if isBackProcess:
                                    xx =  max(stack.keys(), default = 0) + 1
                                    back = subprocess.Popen(ta, executable=xx, stderr=f)
                                    stack[xx].append([back, orginalTa])
                                    print([xx], back.pid)
                                else:
                                    subprocess.run(ta, executable=xx, stderr=f)
                        elif  errAppend:
                            with open(nxt, "a") as f:
                                if isBackProcess:
                                    xx =  max(stack.keys(), default = 0) + 1
                                    back = subprocess.Popen(ta, executable=xx, stderr=f)
                                    stack[xx].append([back, orginalTa])
                                    print([xx], back.pid)
                                else:
                                    subprocess.run(ta, executable=xx, stderr=f)


                    else:
                        if isBackProcess:
                            back =subprocess.Popen(ta, executable=xx)
                            xx =  max(stack.keys(), default = 0) + 1
                            stack[xx].append([back, orginalTa])
                            print([xx], back.pid)
                        else:
                            subprocess.run(ta, executable=xx)

                    break
        else:
            print(f"{ta[0]}: command not found")

    showJobs(stack, main=False)
