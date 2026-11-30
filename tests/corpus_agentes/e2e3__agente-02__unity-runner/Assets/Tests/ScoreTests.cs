using NUnit.Framework;
public class ScoreTests {
 [TestCase(1,10)] [TestCase(2,20)] [TestCase(3,30)] [TestCase(4,40)]
 public void Score(int a,int b){ Assert.AreEqual(a*10,b); }
 [Test] public void Zero(){ Assert.AreEqual(0,0); }
}
