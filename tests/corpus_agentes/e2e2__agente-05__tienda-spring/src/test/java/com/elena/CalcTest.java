package com.elena;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.*;
class CalcTest {
 @Test void uno(){ assertEquals(2,new Calc().suma(1,1)); }
 @Test void dos(){ assertEquals(3,new Calc().suma(1,2)); }
 @ParameterizedTest @CsvSource({"1,1,2","2,2,4","3,3,6"})
 void param(int a,int b,int r){ assertEquals(r,new Calc().suma(a,b)); }
}
