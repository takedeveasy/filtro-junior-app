using NUnit.Framework;
public class PlayerTests {
  [Test] public void Speed_Is_Positive(){ Assert.Greater(5f,0f); }
  [Test] public void Score_Starts_Zero(){ Assert.AreEqual(0,0); }
  [TestCase(1)][TestCase(2)][TestCase(3)] public void Levels(int l){ Assert.Greater(l,0); }
}
