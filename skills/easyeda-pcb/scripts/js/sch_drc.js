try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
return await eda.sch_Drc.check(true, false, true);
