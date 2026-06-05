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
