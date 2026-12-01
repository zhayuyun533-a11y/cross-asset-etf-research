# Offline tests: public FRED observations are supplied as real CSV fixtures.
if (file.exists("r/macro_data.R")) source("r/macro_data.R")
stopifnot("The macro snapshot module must be implemented" = exists("download_macro_snapshot_r"))

check <- function(condition, message) if(!isTRUE(condition)) stop(message,call.=FALSE)
near <- function(actual,expected,tolerance=1e-10) stopifnot(isTRUE(all.equal(as.numeric(actual),as.numeric(expected),tolerance=tolerance,check.attributes=FALSE)))
fails <- function(expr, pattern) {
  answer <- tryCatch({force(expr); ""},error=function(e) conditionMessage(e))
  check(nzchar(answer) && grepl(pattern,answer,ignore.case=TRUE),paste("Expected failure:",pattern,"but received",answer))
  invisible(answer)
}

# FRED Table Data embeds observations beyond the first 1,000 rows separately.
html_file <- tempfile(fileext=".html")
writeLines(c('<!DOCTYPE html><html><table><tr><th>Series ID</th><td>USREC</td></tr>',
 '<tr><th>Frequency</th><td>Monthly</td></tr><tr><th>Units</th><td>+1 or 0</td></tr></table>',
 '<table id="data-table-observations"><tr><th>DATE</th><th>VALUE</th></tr>',
 '<tr><th>2007-01-01</th><td>0</td></tr></table>',
 '<div id="extra-rows">#2007-02-01|1 #2007-03-01|0</div></html>'),html_file)
html_result <- parse_fred_monthly_r(html_file,"USREC")
check(identical(html_result$Period,c("2007-01","2007-02","2007-03")),"Official FRED extra rows must not be silently lost")
near(html_result$Value,c(0,1,0))
unlink(html_file)

root <- tempfile("macro-test-")
dir.create(root)
months <- format(seq(as.Date("2019-01-01"),as.Date("2020-12-01"),by="month"),"%Y-%m")
values <- list(CPIAUCSL=c(rep(100,12),103,102,rep(104,10)),
  FEDFUNDS=c(rep(1,12),1.05,1.10,1.16,1.10,rep(1,8)),
  USREC=c(rep(0,14),1,1,rep(0,8)))
fetch_fixture <- function(url,path) {
  series <- sub(".*[?&]id=([^&]+).*","\\1",url)
  check(series %in% names(values),"Downloader must request the declared FRED series")
  write.csv(data.frame(observation_date=paste0(months,"-01"),value=values[[series]]),path,row.names=FALSE,quote=FALSE)
  lines <- readLines(path)
  lines[1] <- paste0("observation_date,",series)
  writeLines(lines,path)
  invisible(path)
}
path <- file.path(root,"frozen snapshot")
download_macro_snapshot_r("2020-01","2020-12",path,fetch=fetch_fixture)
result <- load_macro_snapshot_r(path,"2020-01","2020-12")
expected <- c("Period","CPIAUCSL","CPIYoYPercent","FEDFUNDS","RateChangePP","USREC","InflationGroup","RateGroup","RecessionGroup")
check(identical(names(result$monthly),expected),"Public monthly schema must stay fixed")
check(nrow(result$monthly)==12,"Run months only, not warmup rows, are returned")
near(result$monthly$CPIYoYPercent[1:3],c(3,2,4))
check(identical(result$monthly$InflationGroup[1:3],c("InflationAtLeast3","InflationBelow3","InflationAtLeast3")),"Inflation boundary3 belongs to at-least3 group")
near(result$monthly$RateChangePP[1:4],c(.05,.05,.06,-.06))
check(identical(result$monthly$RateGroup[1:4],c("Stable","Stable","Rising","Falling")),"Rate changes at exactly.05pp are stable")
check(identical(result$monthly$RecessionGroup[1:4],c("Expansion","Expansion","Recession","Recession")),"USREC0/1 determines labels without hand-written dates")
check(isTRUE(result$metadata$retrospective_only) && isTRUE(result$metadata$revised_history) && identical(result$metadata$point_in_time,FALSE),"Metadata must not imply contemporaneous tradable knowledge")
check(!any(grepl(root,unlist(result$metadata),fixed=TRUE)),"Public metadata cannot expose local input paths")
check(all(c("CPIAUCSL.csv","FEDFUNDS.csv","USREC.csv") %in% names(result$metadata$normalized_hashes)),"Snapshot records normalized file hashes")
check(grepl("Citation",result$metadata$series$USREC$usage),"USREC citation requirement is retained")
subset <- load_macro_snapshot_r(path,"2020-06","2020-08")
check(identical(subset$monthly$Period,c("2020-06","2020-07","2020-08")),"An existing snapshot can serve a covered subperiod")
fails(download_macro_snapshot_r("2020-01","2020-12",path,fetch=fetch_fixture),"exists")
fails(download_macro_snapshot_r("2020-13","2020-12",file.path(root,"badmonth"),fetch=fetch_fixture),"YYYY-MM")
fails(download_macro_snapshot_r("2021-01","2020-12",file.path(root,"reversed"),fetch=fetch_fixture),"start")

# Tampering is detected before revised inputs can be silently consumed.
cat("\n",file=file.path(path,"CPIAUCSL.csv"),append=TRUE)
fails(load_macro_snapshot_r(path,"2020-01","2020-12"),"hash.*CPIAUCSL|CPIAUCSL.*hash")

make_fault <- function(label,change) {
  target <- file.path(root,label)
  fetch <- function(url,path) {
    fetch_fixture(url,path)
    series <- sub(".*[?&]id=([^&]+).*","\\1",url)
    data <- read.csv(path,check.names=FALSE)
    data <- change(data,series)
    write.csv(data,path,row.names=FALSE,quote=FALSE)
  }
  list(path=target,fetch=fetch)
}
bad <- make_fault("gap",function(data,series) if(series=="CPIAUCSL") data[-1,] else data)
fails(download_macro_snapshot_r("2020-01","2020-12",bad$path,fetch=bad$fetch),"CPIAUCSL.*2019-01")
check(!file.exists(bad$path),"A coverage failure must not publish a partial snapshot")
bad <- make_fault("missing",function(data,series) {if(series=="FEDFUNDS") data[14,2] <- NA;data})
fails(download_macro_snapshot_r("2020-01","2020-12",bad$path,fetch=bad$fetch),"FEDFUNDS.*2020-02")
bad <- make_fault("duplicate",function(data,series) if(series=="USREC") rbind(data,data[1,]) else data)
fails(download_macro_snapshot_r("2020-01","2020-12",bad$path,fetch=bad$fetch),"USREC.*duplicate")
bad <- make_fault("invalidrecession",function(data,series) {if(series=="USREC") data[15,2]<-2;data})
fails(download_macro_snapshot_r("2020-01","2020-12",bad$path,fetch=bad$fetch),"USREC.*0.*1")
bad <- make_fault("zeroCPI",function(data,series) {if(series=="CPIAUCSL") data[10,2]<-0;data})
fails(download_macro_snapshot_r("2020-01","2020-12",bad$path,fetch=bad$fetch),"CPIAUCSL.*positive")
bad <- make_fault("wrongdate",function(data,series) {if(series=="CPIAUCSL") data[10,1]<-"2019-10-15";data})
fails(download_macro_snapshot_r("2020-01","2020-12",bad$path,fetch=bad$fetch),"CPIAUCSL.*month")
bad <- make_fault("wrongheader",function(data,series) {if(series=="CPIAUCSL") names(data)[2]<-"OTHER";data})
fails(download_macro_snapshot_r("2020-01","2020-12",bad$path,fetch=bad$fetch),"CPIAUCSL.*column")
failed <- file.path(root,"network failure")
fails(download_macro_snapshot_r("2020-01","2020-12",failed,fetch=function(url,path) stop("network unavailable")),"CPIAUCSL.*CSV")
check(!file.exists(failed),"Network failure cannot create a successful output")

# A rewritten manifest cannot relabel rates or data identities without detection.
clean <- file.path(root,"metadata check")
download_macro_snapshot_r("2020-01","2020-12",clean,fetch=fetch_fixture)
manifest <- jsonlite::fromJSON(file.path(clean,"manifest.json"),simplifyVector=FALSE)
manifest$series$FEDFUNDS$units <- "index"
jsonlite::write_json(manifest,file.path(clean,"manifest.json"),auto_unbox=TRUE,pretty=TRUE)
fails(load_macro_snapshot_r(clean,"2020-01","2020-12"),"FEDFUNDS.*metadata|metadata.*FEDFUNDS")
# One acknowledged official gap can be retained only through an explicit choice.
gap_months <- format(seq(as.Date("2023-01-01"),as.Date("2025-12-01"),by="month"),"%Y-%m")
fetch_known_gap <- function(url,path) {
  series <- sub(".*[?&]id=([^&]+).*","\\1",url)
  value <- if(series=="CPIAUCSL") rep("100",length(gap_months)) else if(series=="FEDFUNDS") rep("1",length(gap_months)) else rep("0",length(gap_months))
  if(series=="CPIAUCSL") value[gap_months=="2025-10"] <- "."
  data <- data.frame(observation_date=paste0(gap_months,"-01"),Value=value)
  names(data)[2] <- series
  write.csv(data,path,row.names=FALSE,quote=FALSE)
}
known <- file.path(root,"known official gap")
fails(download_macro_snapshot_r("2024-01","2025-12",known,fetch=fetch_known_gap),"CPIAUCSL.*2025-10")
download_macro_snapshot_r("2024-01","2025-12",known,fetch=fetch_known_gap,allow_known_cpi_gap=TRUE)
fails(load_macro_snapshot_r(known,"2024-01","2025-12"),"explicit|allow_known")
gap <- load_macro_snapshot_r(known,"2024-01","2025-12",allow_known_cpi_gap=TRUE)
i <- which(gap$monthly$Period=="2025-10")
check(is.na(gap$monthly$CPIAUCSL[i]) && is.na(gap$monthly$CPIYoYPercent[i]),"The missing observation must never be imputed")
check(gap$monthly$InflationGroup[i]=="Missing","Only unavailable inflation classification is marked missing")
check(is.finite(gap$monthly$FEDFUNDS[i]) && gap$monthly$RecessionGroup[i]=="Expansion","Other macro dimensions retain the same month")
check(identical(gap$metadata$missing_policy,"explicit_known_cpi_gap") && length(gap$metadata$missing_observations)==1L,"The specific acknowledged source gap is recorded")
check(gap$metadata$missing_observations[[1]]$Period=="2025-10" && gap$metadata$missing_observations[[1]]$series=="CPIAUCSL","No vague blanket missing-data permission")
fetch_other_gap <- function(url,path) {
  fetch_known_gap(url,path)
  if(grepl("CPIAUCSL",url,fixed=TRUE)) {
    data <- read.csv(path,check.names=FALSE)
    data[data[[1]]=="2025-09-01",2] <- "."
    write.csv(data,path,row.names=FALSE,quote=FALSE)
  }
}
fails(download_macro_snapshot_r("2024-01","2025-12",file.path(root,"othergap"),fetch=fetch_other_gap,allow_known_cpi_gap=TRUE),"CPIAUCSL.*2025-09")
# The same absent CPI level also prevents the following year's YoY comparison.
gap_months <- format(seq(as.Date("2023-01-01"),as.Date("2026-12-01"),by="month"),"%Y-%m")
later <- file.path(root,"known gap later effect")
download_macro_snapshot_r("2025-01","2026-12",later,fetch=fetch_known_gap,allow_known_cpi_gap=TRUE)
later_result <- load_macro_snapshot_r(later,"2025-01","2026-12",allow_known_cpi_gap=TRUE)
check(identical(later_result$monthly$Period[later_result$monthly$InflationGroup=="Missing"],c("2025-10","2026-10")),"No YoY value can be manufactured when its current or year-ago CPI is absent")
check(identical(unlist(later_result$metadata$coverage$inflation_missing_months),c("2025-10","2026-10")),"Derived missing inflation months are recorded separately from the one raw gap")
check(length(later_result$metadata$missing_observations)==1L,"One raw CPI gap must not be relabelled as two raw gaps")
# Public metadata is rebuilt from fixed fields, not arbitrary nested source keys.
manifest <- jsonlite::fromJSON(file.path(later,"manifest.json"),simplifyVector=FALSE)
manifest$series$CPIAUCSL$local_path <- "PRIVATE_PATH_SENTINEL"
manifest$thresholds$private_note <- "PRIVATE_PATH_SENTINEL"
manifest$actual_download_urls$private_path <- "PRIVATE_PATH_SENTINEL"
manifest$provider <- "PRIVATE_PATH_SENTINEL"
jsonlite::write_json(manifest,file.path(later,"manifest.json"),auto_unbox=TRUE,pretty=TRUE)
safe <- load_macro_snapshot_r(later,"2025-01","2026-12",allow_known_cpi_gap=TRUE)
check(!any(grepl("PRIVATE_PATH_SENTINEL",unlist(safe$metadata),fixed=TRUE)),"Nested unknown metadata never leaks into safe output")
unlink(root,recursive=TRUE)
cat("Native R macro snapshot tests passed.\n")
