package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.ConflictException;
public enum ApplicationStatus {
    AWAITING_ACTION, SENT, INTERVIEW, REJECTED, HIRED, WITHDRAWN;
    public void requireTransition(ApplicationStatus next) {
        boolean allowed = switch(this) {
            case AWAITING_ACTION -> next == SENT || next == WITHDRAWN;
            case SENT -> next == INTERVIEW || next == REJECTED || next == HIRED || next == WITHDRAWN;
            case INTERVIEW -> next == REJECTED || next == HIRED || next == WITHDRAWN;
            case REJECTED, HIRED, WITHDRAWN -> false;
        };
        if (!allowed) throw new ConflictException("Transição de status não permitida: "+this+" → "+next);
    }
}

