# Logisim Evolution component library: every chip as one fast behavioural
# component (a Java port of its RTL), in am29xxx.jar.
#
# Needs LOGISIM_JAR (the Logisim Evolution jar: the library compiles against it)
# and a JDK or JRE 21+ with the compiler module (java runs Build.java).
#
#   make            build am29xxx.jar
#   make test       run every chip's Logisim test vectors on its component
#   make test CHIPS="Am2901 Am29327" ARGS="20000 7"

LOGISIM_JAR ?= $(error set LOGISIM_JAR to the Logisim Evolution jar)
SRC := $(wildcard src/am29xxx/*.java)

.PHONY: all test clean
all: am29xxx.jar

am29xxx.jar: $(SRC) Build.java
	java -cp $(LOGISIM_JAR) Build.java

test: am29xxx.jar
	LOGISIM_JAR=$(LOGISIM_JAR) python3 test_lib.py $(CHIPS) $(ARGS)

clean:
	rm -rf build am29xxx.jar
