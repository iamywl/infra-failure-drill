<?xml version="1.0"?>
<!-- 디스크에 discard='unmap'을 붙인다(9단계). 게스트가 지운 블록(fstrim, BlueStore discard)을 qcow2가 호스트에 돌려준다.
     없으면 얇은 볼륨이 쓴 만큼 커지기만 해서, 재복제·복구를 되풀이한 DB 데이터 볼륨이 실제 데이터의 4~7배가 됐다. -->
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output omit-xml-declaration="yes" indent="yes"/>
  <xsl:template match="node()|@*">
    <xsl:copy><xsl:apply-templates select="node()|@*"/></xsl:copy>
  </xsl:template>
  <xsl:template match="/domain/devices/disk[@device='disk']/driver">
    <xsl:copy>
      <xsl:apply-templates select="@*[name() != 'discard']"/>
      <xsl:attribute name="discard">unmap</xsl:attribute>
      <xsl:apply-templates select="node()"/>
    </xsl:copy>
  </xsl:template>
</xsl:stylesheet>
