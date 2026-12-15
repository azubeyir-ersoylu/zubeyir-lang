import unittest

from support import ZubeyirTestCase


class ClassTests(ZubeyirTestCase):
    def test_print_class_and_instance(self):
        self.assert_prints("class Point {} print Point; print Point();",
                           "<class Point>", "<Point instance>")

    def test_fields(self):
        self.assert_prints(
            "class Box {} var b = Box(); b.value = 3; b.value = b.value + 1; print b.value;",
            "4",
        )

    def test_methods_and_this(self):
        self.assert_prints(
            """
            class Greeter {
              greet(name) { print this.greeting + ", " + name; }
            }
            var g = Greeter();
            g.greeting = "Hello";
            g.greet("Zubeyir");
            """,
            "Hello, Zubeyir",
        )

    def test_init_constructor(self):
        self.assert_prints(
            """
            class Point {
              init(x, y) { this.x = x; this.y = y; }
              sum() { return this.x + this.y; }
            }
            print Point(2, 3).sum();
            """,
            "5",
        )

    def test_init_returns_instance_even_with_bare_return(self):
        self.assert_prints(
            """
            class A {
              init() { this.ready = true; return; this.ready = false; }
            }
            var a = A();
            print a.ready;
            print a.init() == a;
            """,
            "true",
            "true",
        )

    def test_bound_method_remembers_this(self):
        self.assert_prints(
            """
            class Counter {
              init() { this.n = 0; }
              tick() { this.n = this.n + 1; return this.n; }
            }
            var c = Counter();
            var tick = c.tick;
            tick(); tick();
            print c.n;
            """,
            "2",
        )

    def test_fields_shadow_methods(self):
        self.assert_prints(
            """
            class A { name() { return "method"; } }
            var a = A();
            fun replacement() { return "field"; }
            a.name = replacement;
            print a.name();
            """,
            "field",
        )

    def test_instances_compare_by_identity(self):
        self.assert_prints("class A {} var a = A(); print a == a; print A() == A();", "true", "false")


class InheritanceTests(ZubeyirTestCase):
    def test_inherited_method(self):
        self.assert_prints(
            "class A { hi() { print \"hi from A\"; } } class B < A {} B().hi();", "hi from A"
        )

    def test_override_and_super(self):
        self.assert_prints(
            """
            class Animal {
              init(name) { this.name = name; }
              speak() { return this.name + " makes a sound"; }
            }
            class Dog < Animal {
              init(name) { super.init(name); this.tricks = 0; }
              speak() { return super.speak() + " (woof)"; }
            }
            var d = Dog("Rex");
            print d.speak();
            print d.tricks;
            """,
            "Rex makes a sound (woof)",
            "0",
        )

    def test_super_across_three_levels(self):
        self.assert_prints(
            """
            class A { who() { return "A"; } }
            class B < A { who() { return "B>" + super.who(); } }
            class C < B { who() { return "C>" + super.who(); } }
            print C().who();
            """,
            "C>B>A",
        )

    def test_super_is_resolved_statically(self):
        # super refers to the superclass of the class where the method is
        # written, not the class of the object it is called on.
        self.assert_prints(
            """
            class A { method() { print "A"; } }
            class B < A { method() { print "B"; } test() { super.method(); } }
            class C < B {}
            C().test();
            """,
            "A",
        )

    def test_inherited_init_arity(self):
        self.assert_prints(
            "class A { init(x) { this.x = x; } } class B < A {} print B(7).x;", "7"
        )


class ClassErrorTests(ZubeyirTestCase):
    def test_undefined_property(self):
        self.assert_runtime_error(
            "class A {}\nvar a = A();\nprint a.missing;", "Undefined property 'missing'.", 3
        )

    def test_undefined_super_method(self):
        self.assert_runtime_error(
            "class A {}\nclass B < A {\n  go() { super.missing(); }\n}\nB().go();",
            "Undefined property 'missing'.",
            3,
        )

    def test_property_on_non_instance(self):
        self.assert_runtime_error('var s = "text";\nprint s.length;',
                                  "Only instances have properties.", 2)

    def test_field_on_non_instance(self):
        self.assert_runtime_error("var n = 1;\nn.x = 2;", "Only instances have fields.", 2)

    def test_superclass_must_be_a_class(self):
        self.assert_runtime_error("var NotClass = 1;\nclass A < NotClass {}",
                                  "Superclass must be a class.", 2)

    def test_constructor_argument_count(self):
        self.assert_runtime_error(
            "class P { init(x, y) {} }\nP(1);", "Expected 2 arguments but got 1.", 2
        )
        self.assert_runtime_error("class Q {}\nQ(1);", "Expected 0 arguments but got 1.", 2)


if __name__ == "__main__":
    unittest.main()
