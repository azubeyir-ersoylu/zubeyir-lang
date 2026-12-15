# Zubeyir

A small dynamically typed programming language with a tree-walking interpreter in Python: closures, classes, inheritance and lists.

```zb
class Greeter {
  init(name) { this.name = name; }
  greet() { print "Hello, " + this.name + "!"; }
}

var names = ["Ada", "Linus", "Grace"];
for (var i = 0; i < len(names); i = i + 1) {
  Greeter(names[i]).greet();
}
```

Zubeyir is a learning and portfolio project. It is written from scratch in plain Python (standard library only) and it is complete enough to run real programs: recursion, closures, classes with inheritance, and lists.

## Quick start

You need Python 3.10 or newer. There is nothing to install.

```sh
git clone https://github.com/azubeyir-ersoylu/zubeyir-lang.git
cd zubeyir-lang

python -m zubeyir examples/fibonacci.zb   # run a file
python -m zubeyir                         # start the REPL
```

In the REPL, type a statement and press Enter. Unfinished input (an open `{`, for example) continues on the next line; a blank line ends it. Exit with Ctrl+D, or Ctrl+Z then Enter on Windows.

```
> var a = [1, 2, 3];
> append(a, 4);
> print a;
[1, 2, 3, 4]
```

## Language tour

### Values and operators

Zubeyir has numbers (64-bit floats), strings, `true`/`false`, `nil` and lists.

```zb
print 1 + 2 * 3;        // 7
print 7 / 2;            // 3.5
print 3.0;              // 3 (whole numbers print without decimals)
print "foo" + "bar";    // foobar
print 1 == "1";         // false: no implicit type conversion
print !nil;             // true
print "Total: " + str(42);   // Total: 42
```

- Arithmetic: `+ - * /`. Division by zero is a runtime error.
- Comparison: `< <= > >=` (numbers only), equality: `== !=` (any values).
- `+` adds two numbers or joins two strings. Mixing them is an error; convert with `str()` first.
- Logic: `!`, `and`, `or`. `and`/`or` short-circuit and return one of their operands.
- Truthiness: `nil` and `false` are falsy. Everything else, including `0` and `""`, is truthy.

### Variables and scope

```zb
var greeting = "hi";
var nothing;            // nil
{
  var greeting = "inner";
  print greeting;       // inner
}
print greeting;         // hi
```

### Control flow

```zb
if (temperature > 25) {
  print "warm";
} else {
  print "cold";
}

var n = 3;
while (n > 0) { print n; n = n - 1; }

for (var i = 0; i < 3; i = i + 1) { print i; }
```

### Functions and closures

Functions are first-class values. An inner function keeps access to the variables around it, even after the outer function returned.

```zb
fun makeCounter() {
  var count = 0;
  fun increment() {
    count = count + 1;
    return count;
  }
  return increment;
}

var counter = makeCounter();
print counter();   // 1
print counter();   // 2
```

### Classes and inheritance

Classes have methods, `this`, an `init` constructor, single inheritance with `<`, and `super`.

```zb
class Animal {
  init(name) { this.name = name; }
  speak() { return this.name + " makes a sound"; }
}

class Dog < Animal {
  speak() { return super.speak() + ": woof"; }
}

print Dog("Rex").speak();   // Rex makes a sound: woof
```

### Lists

```zb
var numbers = [5, 3, 8];
print numbers[0];         // 5
numbers[0] = 10;
append(numbers, 1);
print numbers;            // [10, 3, 8, 1]
print len(numbers);       // 4
```

### Built-in functions

| Function | Description |
| --- | --- |
| `len(x)` | Length of a list or a string. |
| `append(list, value)` | Adds `value` to the end of `list`. Returns `nil`. |
| `str(x)` | The text `print` would show for `x`, as a string: `str(5)` is `"5"`, `str(3.5)` is `"3.5"`, `str(nil)` is `"nil"`, `str([1, "a"])` is `[1, "a"]` (with the quotes). |
| `clock()` | Seconds from a fixed starting point, as a number. Useful for timing code. |

## Lists: the main difference from Lox

Zubeyir follows the design of Lox, the language from Robert Nystrom's book *Crafting Interpreters*, and adds built-in lists:

- **Literals:** `[1, 2, 3]`, `[]`, nested `[[1, 2], [3]]`, and any mix of value types.
- **Indexing:** read with `list[i]`, write with `list[i] = value`. Indexes can be chained (`grid[1][2]`) and combined with properties (`this.items[0] = x`). An assignment is an expression and returns the assigned value.
- **Checked indexes:** an index must be a whole number with `0 <= index < len(list)`. Anything else (`l[1.5]`, `l["0"]`, `l[-1]`, `l[len(l)]`) is a runtime error with the line number.
- **Reference semantics:** lists are shared, not copied. Assigning a list to another variable or passing it to a function gives access to the same list. `==` compares lists by identity, just like instances.
- **Printing:** `print [1, "two", nil]` shows `[1, "two", nil]`. Strings inside a list are quoted so `["1"]` and `[1]` look different, and a list that contains itself prints as `[...]`.

These additions touch every stage: two new tokens (`[` and `]`) in the scanner, new grammar rules for list literals, indexing and index assignment in the parser, new nodes for the resolver, and the runtime checks in the interpreter.

## Errors

Every error shows the line it comes from. Static errors are found before anything runs; runtime errors stop the program at the failing line.

```
[line 3] Error at ';': Expect expression.
[line 7] Error at 'return': Can't return from top-level code.
[line 12] Runtime error: List index 3 is out of range for a list of length 3.
[line 2] Runtime error: Stack overflow.
```

The resolver reports, among others: `return` outside a function, reading a local variable in its own initializer, `this` or `super` outside a class, and a class inheriting from itself. Runtime errors cover wrong operand types, calling something that is not a function, a wrong number of arguments, undefined variables and properties, and bad list indexes. Endless recursion is reported as `Stack overflow.` instead of crashing the interpreter.

Exit codes when running a file:

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 64 | Wrong command usage (too many arguments, file cannot be read) |
| 65 | Syntax or resolver error |
| 70 | Runtime error |

The REPL prints the error and keeps running.

## Architecture

The source code goes through four stages, one module each:

```
source text ─► Scanner ─► tokens ─► Parser ─► AST ─► Resolver ─► Interpreter ─► output
```

| Module | Role |
| --- | --- |
| `zubeyir/scanner.py` | Turns the source text into tokens, each with its line number. |
| `zubeyir/parser.py` | Recursive descent parser. Builds the AST and recovers from errors so it can report several at once. `for` loops are rewritten as `while` loops here. |
| `zubeyir/nodes.py` | AST node classes (plain dataclasses). |
| `zubeyir/resolver.py` | Static pass: computes how far up the scope chain each local variable lives, and reports scope errors. |
| `zubeyir/interpreter.py` | Walks the AST and evaluates it. |
| `zubeyir/environment.py` | Nested scopes that map names to values. |
| `zubeyir/runtime.py` | Runtime values: functions, classes, instances, truthiness, equality and printing. |
| `zubeyir/natives.py` | Built-in functions: `clock`, `len`, `append`, `str`. |
| `zubeyir/errors.py` | Error types; every error carries a line number. |
| `zubeyir/session.py` | Runs source through all stages and maps errors to exit codes. |
| `zubeyir/cli.py` | Command line: file runner and REPL. |

A few implementation choices:

- **Static resolution.** The resolver stores, for each local variable use, the number of scopes between the use and the declaration. The interpreter jumps straight to that scope, so closures always see the variable that was in scope where they were written.
- **Return without exceptions.** Executing a statement returns either `None` or a small `ReturnSignal`; blocks and loops pass the signal up until the function call receives it.
- **Dispatch tables.** The resolver and the interpreter look up a handler by node type in a dictionary instead of using a visitor class hierarchy.
- **Stack overflow.** Deep recursion raises Python's `RecursionError`. The interpreter catches it at the call site and reports `Stack overflow.` with the line number. The command line raises Python's recursion limit moderately (to 10,000) so ordinary recursive programs have room.

## Examples

The [`examples/`](examples) folder contains:

- `fibonacci.zb`: recursion and an iterative version that builds a list
- `closures.zb`: counters and other closures
- `classes.zb`: inheritance, `super` and bound methods
- `lists.zb`: list operations plus `map`, `filter` and `reverse` written in Zubeyir
- `inventory.zb`: a longer program that combines classes, closures and lists

The expected output of each example is in `examples/expected/`, and the test suite checks it.

## Running the tests

```sh
python -m unittest discover tests
```

The tests use only the standard `unittest` module. They cover each stage (scanner, parser, resolver, environment, interpreter), every language feature and error case, the command line (exit codes, REPL), and all example programs.

## Credits

Zubeyir is inspired by Part II of [*Crafting Interpreters*](https://craftinginterpreters.com/) by Robert Nystrom, which describes the tree-walking interpreter for the Lox language. This is an independent Python implementation, not a port of the book's Java code, and it adds lists to the language.

## License

[MIT](LICENSE)
