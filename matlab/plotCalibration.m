function plotCalibration(profile,boundaries,labels,outputDir)
% Export a synthetic activity/coverage figure to a fresh directory.
[ok,msg,id] = mkdir(outputDir);
assert(ok && isempty(id),'Expected a new output directory: %s',msg);
fig = figure('Visible','off');
cleanup = onCleanup(@() close(fig));
tiledlayout(fig,2,1);
ax = nexttile;
activity = profile.activityDb;
activity(profile.count<2) = NaN;
plot(ax,profile.centersSec,activity,'-o','MarkerSize',2);
ylabel(ax,'Profile change (dB)');
title(ax,'Synthetic calibration activity');
xline(ax,boundaries(1:end-1),'--',labels);
ax = nexttile;
stairs(ax,profile.centersSec,profile.count);
yline(ax,2,'--','Profile support');
xline(ax,boundaries,':');
xlabel(ax,'Seconds from synthetic baseline');
ylabel(ax,'Frames per second');
exportgraphics(fig,fullfile(outputDir,'synthetic-calibration.png'));
end
